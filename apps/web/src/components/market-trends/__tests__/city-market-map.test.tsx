import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { CityMarketMap } from '../city-market-map';
import { summariseCity } from '../city-market-stats';
import type { Property, SearchResultItem } from '@/lib/types';

/**
 * The catalogue on the default map (MapLibre GL on OpenFreeMap).
 *
 * The map instance is mocked; the test checks that every city becomes a
 * marker at its coordinates, that a click picks the city, that the range
 * pins appear for the filtered sales, and that zoom, fit and fullscreen
 * drive the shared shell.
 */
const mockMap = {
  zoomIn: jest.fn(),
  zoomOut: jest.fn(),
  fitBounds: jest.fn(),
  on: jest.fn(),
  off: jest.fn(),
  getZoom: jest.fn(() => 6),
  easeTo: jest.fn(),
};
const mockUseMaplibreMap = jest.fn(() => ({ map: mockMap, theme: 'light' }));

jest.mock('@/components/map/use-maplibre', () => ({
  useMaplibreMap: (...args: unknown[]) => mockUseMaplibreMap(...args),
}));

const mockPush = jest.fn();
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush }),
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
        return this;
      }
      remove() {
        const index = mockMarkers.indexOf(this);
        if (index >= 0) mockMarkers.splice(index, 1);
      }
    },
  },
}));

function makeProperty(overrides: Partial<Property> = {}): Property {
  return {
    id: 'p1',
    title: 'Apartment',
    city: 'Warsaw',
    country: 'Poland',
    property_type: 'apartment',
    listing_type: 'sale',
    has_parking: false,
    has_garden: false,
    has_pool: false,
    has_garage: false,
    has_bike_room: false,
    price: 500000,
    currency: 'PLN',
    area_sqm: 50,
    ...overrides,
  } as Property;
}

function makeResults(properties: Property[]): SearchResultItem[] {
  return properties.map((property, index) => ({ property, score: 0.95 - index * 0.05 }));
}

const warsaw = summariseCity('Warsaw', makeResults([makeProperty()]));
const lublin = summariseCity('Lublin', []);

describe('CityMarketMap', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockMarkers.length = 0;
  });

  it('draws one marker per city of the catalogue at [lon, lat]', async () => {
    render(<CityMarketMap cities={[warsaw, lublin]} selected={null} onSelect={() => {}} />);

    await waitFor(() => expect(mockMarkers).toHaveLength(2));
    expect(mockMarkers[0].lngLat).toEqual([21.0122, 52.2297]);
    expect(mockMarkers[0].element.getAttribute('data-city')).toBe('Warsaw');
    expect(mockMarkers[1].element.getAttribute('data-city')).toBe('Lublin');
  });

  it('hands the picked city back', async () => {
    const onSelect = jest.fn();
    render(<CityMarketMap cities={[warsaw, lublin]} selected={null} onSelect={onSelect} />);

    await waitFor(() => expect(mockMarkers).toHaveLength(2));
    mockMarkers[1].element.click();

    expect(onSelect).toHaveBeenCalledWith('Lublin');
  });

  it('draws the filtered sale listings as price pins and opens their page', async () => {
    render(
      <CityMarketMap
        cities={[warsaw]}
        selected="Warsaw"
        onSelect={() => {}}
        salePoints={[
          { id: 's1', lat: 52.24, lon: 21.01, price: 450000, currency: 'PLN', title: 'Sale' },
        ]}
      />
    );

    await waitFor(() => expect(mockMarkers).toHaveLength(2));
    const sale = mockMarkers[1];
    expect(sale.element.getAttribute('data-testid')).toBe('city-sale-pin');
    expect(sale.lngLat).toEqual([21.01, 52.24]);
    sale.element.click();
    expect(mockPush).toHaveBeenCalledWith('/en/property/s1');
  });

  it('says what the two kinds of marker mean', () => {
    render(<CityMarketMap cities={[warsaw]} selected={null} onSelect={() => {}} />);

    expect(screen.getByText('listings in catalogue')).toBeInTheDocument();
    expect(screen.getByText('no listings yet')).toBeInTheDocument();
  });

  it('drives the map through the shared zoom, fit and fullscreen controls', async () => {
    const { container } = render(
      <CityMarketMap cities={[warsaw]} selected={null} onSelect={() => {}} />
    );
    const frame = screen.getByTestId('city-map-frame');

    fireEvent.click(screen.getByTestId('city-map-zoom-in'));
    fireEvent.click(screen.getByTestId('city-map-zoom-out'));
    fireEvent.click(screen.getByTestId('city-map-fit'));
    expect(mockMap.zoomIn).toHaveBeenCalledTimes(1);
    expect(mockMap.zoomOut).toHaveBeenCalledTimes(1);
    expect(mockMap.fitBounds).toHaveBeenCalledTimes(1);

    expect(frame).toHaveAttribute('data-expanded', 'false');
    fireEvent.click(screen.getByTestId('city-map-expand'));
    expect(frame).toHaveAttribute('data-expanded', 'true');
    expect(container.querySelector('.fixed.inset-0')).not.toBeNull();

    // The map stays mounted while expanded, and Escape closes the overlay.
    expect(mockUseMaplibreMap).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({ expanded: true })
    );
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(frame).toHaveAttribute('data-expanded', 'false');
  });
});
