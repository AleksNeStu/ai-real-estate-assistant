import { render, screen, waitFor } from '@testing-library/react';
import type { MapHandle, PropertyMapPoint } from '../property-map-utils';

/**
 * The default search map (MapLibre GL on OpenFreeMap).
 *
 * The map instance itself is mocked: the test checks that the points become
 * DOM markers at [lon, lat], that the view fits them, that the page's handle
 * drives the instance and that the expanded state reaches the gesture
 * contract.
 */
const mockMap = {
  zoomIn: jest.fn(),
  zoomOut: jest.fn(),
  fitBounds: jest.fn(),
  on: jest.fn(),
  off: jest.fn(),
  getZoom: jest.fn(() => 12),
  easeTo: jest.fn(),
};
const mockUseMaplibreMap = jest.fn(() => ({ map: mockMap, theme: 'light' }));

jest.mock('@/components/map/use-maplibre', () => ({
  useMaplibreMap: (...args: unknown[]) => mockUseMaplibreMap(...args),
}));

const mockMarkers: Array<{ element: HTMLElement; lngLat: [number, number] }> = [];

jest.mock('maplibre-gl', () => ({
  __esModule: true,
  default: {
    Marker: class {
      element: HTMLElement;
      lngLat: [number, number] = [0, 0];
      constructor(options: { element: HTMLElement }) {
        this.element = options.element;
        mockMarkers.push(this);
      }
      setLngLat(lngLat: [number, number]) {
        this.lngLat = lngLat;
        return this;
      }
      addTo() {
        document.body.appendChild(this.element);
        return this;
      }
      remove() {
        const index = mockMarkers.indexOf(this);
        if (index >= 0) mockMarkers.splice(index, 1);
        this.element.remove();
      }
    },
    Popup: class {
      setLngLat() {
        return this;
      }
      setDOMContent() {
        return this;
      }
      addTo() {
        return this;
      }
      remove() {}
    },
  },
}));

import PropertyMapMaplibre from '../property-map-maplibre';

const points: PropertyMapPoint[] = [
  {
    id: 'a',
    lat: 50.06,
    lon: 19.94,
    title: 'Flat A',
    city: 'Kraków',
    price: 450000,
    currency: 'PLN',
    listing_type: 'sale',
  },
  {
    id: 'b',
    lat: 50.08,
    lon: 19.98,
    title: 'Flat B',
    city: 'Kraków',
    price: 600000,
    currency: 'PLN',
    listing_type: 'sale',
  },
];

describe('PropertyMapMaplibre', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockMarkers.length = 0;
  });

  it('draws one price marker per point at [lon, lat] and fits the view', async () => {
    render(<PropertyMapMaplibre points={points} />);

    await waitFor(() => expect(screen.getAllByTestId('map-price-pin')).toHaveLength(2));
    expect(mockMarkers.map((marker) => marker.lngLat)).toEqual([
      [19.94, 50.06],
      [19.98, 50.08],
    ]);
    expect(mockMap.fitBounds).toHaveBeenCalledWith(
      [
        [19.94, 50.06],
        [19.98, 50.08],
      ],
      expect.objectContaining({ maxZoom: 15 })
    );
  });

  it('hands the page a handle that drives the map instance', async () => {
    let handle: MapHandle | null = null;
    render(
      <PropertyMapMaplibre
        points={points}
        onReady={(ready) => {
          handle = ready;
        }}
      />
    );

    await waitFor(() => expect(handle).not.toBeNull());
    handle!.zoomIn();
    handle!.zoomOut();
    expect(mockMap.zoomIn).toHaveBeenCalledTimes(1);
    expect(mockMap.zoomOut).toHaveBeenCalledTimes(1);
  });

  it('passes the expanded state to the gesture contract', async () => {
    const { rerender } = render(<PropertyMapMaplibre points={points} expanded={false} />);
    expect(mockUseMaplibreMap).toHaveBeenLastCalledWith(
      expect.anything(),
      expect.objectContaining({ expanded: false, zoom: 12 })
    );

    rerender(<PropertyMapMaplibre points={points} expanded />);
    expect(mockUseMaplibreMap).toHaveBeenLastCalledWith(
      expect.anything(),
      expect.objectContaining({ expanded: true })
    );
  });

  it('reports a clicked marker through onMarkerClick', async () => {
    const onMarkerClick = jest.fn();
    render(<PropertyMapMaplibre points={points} onMarkerClick={onMarkerClick} />);

    const pins = await screen.findAllByTestId('map-price-pin');
    pins[1].click();

    expect(onMarkerClick).toHaveBeenCalledWith(points[1]);
  });

  it('reports an unavailable WebGL context so the caller can draw the fallback', async () => {
    mockUseMaplibreMap.mockReturnValueOnce({ map: null, theme: 'light', unavailable: true });
    const onUnavailable = jest.fn();
    render(<PropertyMapMaplibre points={points} onUnavailable={onUnavailable} />);

    await waitFor(() => expect(onUnavailable).toHaveBeenCalledTimes(1));
    expect(screen.queryByTestId('map-price-pin')).not.toBeInTheDocument();
  });
});
