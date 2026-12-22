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
  fitBounds: jest.fn(),
  on: jest.fn(),
  off: jest.fn(),
  getZoom: jest.fn(() => 12),
  isStyleLoaded: jest.fn(() => true),
  getSource: jest.fn(),
  addSource: jest.fn(),
  addLayer: jest.fn(),
  getLayer: jest.fn(),
};
const mockCamera = { zoomIn: jest.fn(), zoomOut: jest.fn(), fitAll: jest.fn() };
const mockUseMaplibreMap = jest.fn(() => ({ map: mockMap, theme: 'light', ...mockCamera }));

jest.mock('@/components/map/use-maplibre', () => ({
  ...jest.requireActual('@/components/map/use-maplibre'),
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

import { highlightMarker } from '@/components/map/map-markers';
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
    expect(mockUseMaplibreMap).toHaveBeenLastCalledWith(
      expect.anything(),
      expect.objectContaining({
        bounds: [
          [19.94, 50.06],
          [19.98, 50.08],
        ],
      })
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
    expect(mockCamera.zoomIn).toHaveBeenCalledTimes(1);
    expect(mockCamera.zoomOut).toHaveBeenCalledTimes(1);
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

  it('makes every price a labelled button, so the map works from the keyboard', async () => {
    render(<PropertyMapMaplibre points={points} />);

    const pins = await screen.findAllByTestId('map-price-pin');
    expect(pins[0].tagName).toBe('BUTTON');
    expect(pins[0]).toHaveAccessibleName(/450.*Flat A/);
  });

  it('reports the listing under the pointer', async () => {
    const onHighlight = jest.fn();
    render(<PropertyMapMaplibre points={points} onHighlight={onHighlight} />);

    const pins = await screen.findAllByTestId('map-price-pin');
    pins[1].dispatchEvent(new MouseEvent('mouseenter'));
    expect(onHighlight).toHaveBeenLastCalledWith('b');
    pins[1].dispatchEvent(new MouseEvent('mouseleave'));
    expect(onHighlight).toHaveBeenLastCalledWith(null);
  });

  it('lights up the one listing the page points at', async () => {
    render(<PropertyMapMaplibre points={points} />);
    const pins = await screen.findAllByTestId('map-price-pin');
    const box = document.createElement('div');
    box.append(...pins);

    highlightMarker(box, 'b');
    expect(pins.map((pin) => pin.hasAttribute('data-active'))).toEqual([false, true]);
    highlightMarker(box, null);
    expect(pins.map((pin) => pin.hasAttribute('data-active'))).toEqual([false, false]);
  });

  it('draws the heat of the listings when the toolbar asks for it', async () => {
    const { rerender } = render(<PropertyMapMaplibre points={points} />);
    expect(mockMap.addLayer).not.toHaveBeenCalled();

    rerender(<PropertyMapMaplibre points={points} showHeatmap heatmapMode="price" />);
    expect(mockMap.addLayer).toHaveBeenCalledWith(expect.objectContaining({ type: 'heatmap' }));
    const data = mockMap.addSource.mock.calls[0][1].data;
    expect(data.features.map((f: { properties: { weight: number } }) => f.properties.weight)).toEqual([
      0.1, 1,
    ]);
  });

  it('reports an unavailable WebGL context so the caller can draw the fallback', async () => {
    mockUseMaplibreMap.mockReturnValueOnce({
      map: null,
      theme: 'light',
      unavailable: true,
      ...mockCamera,
    } as never);
    const onUnavailable = jest.fn();
    render(<PropertyMapMaplibre points={points} onUnavailable={onUnavailable} />);

    await waitFor(() => expect(onUnavailable).toHaveBeenCalledTimes(1));
    expect(screen.queryByTestId('map-price-pin')).not.toBeInTheDocument();
  });
});
