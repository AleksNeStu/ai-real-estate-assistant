import { render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import PropertyMap from '../property-map';

const fitBoundsMock = jest.fn();
const setViewMock = jest.fn();
const divIconMock = jest.fn(() => ({}));

jest.mock('leaflet', () => ({
  divIcon: (...args: unknown[]) => divIconMock(...args),
}));

jest.mock('react-leaflet', () => {
  // The map instance is one object for the life of the map. A mock that
  // builds a new one on every render would make every effect that depends on
  // the map run again on every render - a behaviour the real library does not
  // have, and one that hides what the component actually does.
  //
  // The instance is built on first use: the factory runs before the mocks
  // above exist.
  let map: { fitBounds: unknown; setView: unknown; getPane: () => null } | undefined;
  const getMap = () => {
    if (!map) {
      map = { fitBounds: fitBoundsMock, setView: setViewMock, getPane: () => null };
    }
    return map;
  };
  const events = { getZoom: () => 12 };
  return {
    MapContainer: ({ children }: { children: ReactNode }) => <div data-testid="map">{children}</div>,
    TileLayer: () => <div data-testid="tile" />,
    Marker: ({
      children,
      position,
      eventHandlers,
    }: {
      children: ReactNode;
      position: unknown;
      eventHandlers?: { click?: () => void };
    }) => (
      <div data-testid="marker" data-position={JSON.stringify(position)}>
        <button type="button" data-testid="marker-click" onClick={() => eventHandlers?.click?.()}>
          click
        </button>
        {children}
      </div>
    ),
    Popup: ({ children }: { children: ReactNode }) => <div data-testid="popup">{children}</div>,
    // The map hands out its tile pane so the theme can filter the tiles; the
    // double has no pane, which is what a map without a raster layer looks like.
    useMap: () => getMap(),
    useMapEvents: () => events,
  };
});

describe('PropertyMap', () => {
  beforeEach(() => {
    // mockReset, not mockClear: a test that watches what the map did while it
    // moved installs an implementation, and it must not outlive the test.
    fitBoundsMock.mockReset();
    setViewMock.mockClear();
    divIconMock.mockClear();
  });

  it('renders markers and popup content for points', () => {
    render(
      <PropertyMap
        points={[
          {
            id: 'a',
            lat: 52.23,
            lon: 21.01,
            title: 'A',
            city: 'Warsaw',
            country: 'PL',
            price: 100000,
          },
          { id: 'b', lat: 52.24, lon: 21.02, title: 'B', city: 'Warsaw', country: 'PL' },
        ]}
      />
    );

    expect(screen.getAllByTestId('marker')).toHaveLength(2);
    expect(screen.getByText('A')).toBeInTheDocument();
    expect(screen.getAllByText('Warsaw, PL')).toHaveLength(2);
    // A listing that names no currency is priced in the catalogue's (PLN),
    // never in dollars - the old expectation encoded the dollar fallback.
    expect(screen.getByText(/PLN\s100,000/)).toBeInTheDocument();
    expect(screen.queryByText('$100,000')).not.toBeInTheDocument();
    expect(screen.getByText('B')).toBeInTheDocument();
  });

  it('fits bounds when points are present', () => {
    render(
      <PropertyMap
        points={[
          { id: 'a', lat: 1, lon: 2 },
          { id: 'b', lat: 3, lon: 4 },
        ]}
      />
    );
    expect(fitBoundsMock).toHaveBeenCalledTimes(1);
    expect(fitBoundsMock).toHaveBeenCalledWith(
      [
        [1, 2],
        [3, 4],
      ],
      // The view moves without an animation: a view that moves under a
      // mounted tile layer makes the browser cancel the tiles it has already
      // asked for.
      { padding: [56, 36], animate: false }
    );
  });

  it('mounts the tiles after the view has settled, never before it', () => {
    // What the map looked like at the moment it moved.
    const tilesAtFit: (Element | null)[] = [];
    fitBoundsMock.mockImplementation(() => {
      tilesAtFit.push(document.querySelector('[data-testid="tile"]'));
    });

    render(
      <PropertyMap
        points={[
          { id: 'a', lat: 1, lon: 2 },
          { id: 'b', lat: 3, lon: 4 },
        ]}
      />
    );

    // The tiles were not mounted when the map moved - they would have asked
    // for the tiles of a view the map abandons a moment later, and the
    // browser cancels every one of them.
    expect(tilesAtFit).toHaveLength(1);
    expect(tilesAtFit[0]).toBeNull();
    // And they are mounted once the view has settled.
    expect(screen.getByTestId('tile')).toBeInTheDocument();
  });

  it('mounts the tiles at once when there is nothing to fit', () => {
    render(<PropertyMap points={[]} />);

    // Nothing to fit means nothing to wait for: the map is never a grey box.
    expect(screen.getByTestId('tile')).toBeInTheDocument();
    expect(fitBoundsMock).not.toHaveBeenCalled();
  });

  it('does not fit bounds when no points are present', () => {
    render(<PropertyMap points={[]} />);
    expect(fitBoundsMock).not.toHaveBeenCalled();
  });

  it('draws the markers with the tokens of the theme, not with raw colors', () => {
    render(
      <PropertyMap
        points={[{ id: 'a', lat: 52.23, lon: 21.01, title: 'A', city: 'Warsaw', country: 'PL' }]}
      />
    );

    expect(divIconMock).toHaveBeenCalled();
    const html = divIconMock.mock.calls.map((call) => (call[0] as { html: string }).html).join(' ');
    // The mark is a class of `globals.css`, where the tokens are.
    expect(html).toContain('class="map-chip"');
    expect(html).not.toMatch(/#[0-9a-fA-F]{3,6}\b|hsl\(/);
  });

  it('states the price on the pin, so the map answers what the listing costs', () => {
    render(
      <PropertyMap
        points={[
          {
            id: 'a',
            lat: 52.23,
            lon: 21.01,
            title: 'A',
            city: 'Warsaw',
            country: 'PL',
            price: 322000,
            currency: 'PLN',
          },
        ]}
      />
    );

    const html = divIconMock.mock.calls.map((call) => (call[0] as { html: string }).html).join(' ');

    // The pin is the price - the same price the popup prints.
    expect(html).toContain('322');
    // The same chip every map of the product draws.
    expect(html).toContain('class="map-chip"');
  });

  it('draws a pin without a price when the listing has none', () => {
    render(
      <PropertyMap
        points={[{ id: 'a', lat: 52.23, lon: 21.01, title: 'A', city: 'Warsaw', country: 'PL' }]}
      />
    );

    const html = divIconMock.mock.calls.map((call) => (call[0] as { html: string }).html).join(' ');

    expect(html).toContain('—');
  });

  it('clusters dense points and renders a cluster popup summary', () => {
    const points = Array.from({ length: 80 }, (_, idx) => ({
      id: `p-${idx}`,
      lat: 52.23 + idx * 0.000001,
      lon: 21.01 + idx * 0.000001,
      title: `Property ${idx}`,
      city: 'Warsaw',
      country: 'PL',
    }));

    render(<PropertyMap points={points} />);

    expect(screen.getAllByTestId('marker').length).toBeLessThan(points.length);
    expect(screen.getByText('80 properties in this area')).toBeInTheDocument();
    expect(screen.getByText('Property 0')).toBeInTheDocument();
  });

  it('fits bounds when clicking a cluster marker', () => {
    const points = Array.from({ length: 80 }, (_, idx) => ({
      id: `p-${idx}`,
      lat: 52.23 + idx * 0.000001,
      lon: 21.01 + idx * 0.000001,
      title: `Property ${idx}`,
    }));

    render(<PropertyMap points={points} />);

    expect(screen.getAllByTestId('marker').length).toBeLessThan(points.length);
    const clickButtons = screen.getAllByTestId('marker-click');
    clickButtons[0].click();

    expect(setViewMock).not.toHaveBeenCalled();
    expect(fitBoundsMock).toHaveBeenCalledTimes(2);

    const lats = points.map((p) => p.lat);
    const lons = points.map((p) => p.lon);
    const minLat = Math.min(...lats);
    const maxLat = Math.max(...lats);
    const minLon = Math.min(...lons);
    const maxLon = Math.max(...lons);

    expect(fitBoundsMock).toHaveBeenLastCalledWith(
      [
        [minLat, minLon],
        [maxLat, maxLon],
      ],
      { padding: [56, 36], maxZoom: 14 }
    );
  });

  it('uses default center when no points are provided', () => {
    render(<PropertyMap points={[]} />);

    expect(screen.getByTestId('map')).toBeInTheDocument();
    expect(fitBoundsMock).not.toHaveBeenCalled();
  });

  it('renders cluster with truncated title list', () => {
    const points = Array.from({ length: 80 }, (_, idx) => ({
      id: `p-${idx}`,
      lat: 52.23 + idx * 0.000001,
      lon: 21.01 + idx * 0.000001,
      title: `Property ${idx}`,
      city: 'Warsaw',
      country: 'PL',
    }));

    render(<PropertyMap points={points} />);

    // Should show first 5 titles in cluster popup
    expect(screen.getByText('Property 0')).toBeInTheDocument();
    expect(screen.getByText('Property 1')).toBeInTheDocument();
    expect(screen.getByText('Property 2')).toBeInTheDocument();
    expect(screen.getByText('Property 3')).toBeInTheDocument();
    expect(screen.getByText('Property 4')).toBeInTheDocument();
  });

  it('handles cluster click when no bounds can be computed', () => {
    const points = Array.from({ length: 80 }, (_, idx) => ({
      id: `p-${idx}`,
      lat: 52.23, // All same lat - no bounds
      lon: 21.01, // All same lon - no bounds
      title: `Property ${idx}`,
    }));

    render(<PropertyMap points={points} />);

    const clickButtons = screen.getAllByTestId('marker-click');
    clickButtons[0].click();

    // Should use setView instead of fitBounds when no bounds (minLat === maxLat and minLon === maxLon)
    // When all points are the same, computeBounds returns null, so it zooms in
    expect(fitBoundsMock).toHaveBeenCalledTimes(2); // Initial fit + cluster click (with null bounds defaults to zoom)
  });

  it('renders cluster without titles when all properties are untitled', () => {
    const points = Array.from({ length: 80 }, (_, idx) => ({
      id: `p-${idx}`,
      lat: 52.23 + idx * 0.000001,
      lon: 21.01 + idx * 0.000001,
      city: 'Warsaw',
      country: 'PL',
      // No title - all filtered out as undefined
    }));

    render(<PropertyMap points={points} />);

    // Should show cluster with count but without individual title list
    expect(screen.getByText('80 properties in this area')).toBeInTheDocument();
  });

  it('handles empty city and country in popup', () => {
    render(
      <PropertyMap
        points={[
          { id: 'a', lat: 52.23, lon: 21.01, title: 'Test Property' },
          // No city or country
        ]}
      />
    );

    expect(screen.getByText('Location unavailable')).toBeInTheDocument();
  });
});
