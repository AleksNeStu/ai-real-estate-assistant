import { render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';

import CityMarketMapLeaflet from '../city-market-map-leaflet';
import { summariseCity } from '../city-market-stats';
import type { Property, SearchResultItem } from '@/lib/types';

/**
 * The opt-in raster fallback (NEXT_PUBLIC_MAP_PROVIDER=leaflet): one
 * Leaflet marker per city at its coordinates and a click that picks a city.
 */
const getPaneMock = jest.fn(() => ({ style: {} as CSSStyleDeclaration }));
const mockLeafletMap = {
  getPane: getPaneMock,
  zoomIn: jest.fn(),
  zoomOut: jest.fn(),
  fitBounds: jest.fn(),
};

jest.mock('leaflet', () => ({
  divIcon: jest.fn(() => ({})),
}));

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children: ReactNode }) => <div data-testid="map">{children}</div>,
  TileLayer: () => <div data-testid="tile" />,
  Marker: ({
    position,
    eventHandlers,
  }: {
    position: unknown;
    eventHandlers?: { click?: () => void };
  }) => (
    <div data-testid="marker" data-position={JSON.stringify(position)}>
      <button type="button" data-testid="marker-click" onClick={() => eventHandlers?.click?.()}>
        click
      </button>
    </div>
  ),
  // react-leaflet returns the one map instance; return the same object here so
  // effects keyed on it do not re-run on every render.
  useMap: () => mockLeafletMap,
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

describe('CityMarketMapLeaflet (fallback)', () => {
  beforeEach(() => {
    getPaneMock.mockClear();
  });

  it('draws one marker per city at its coordinates and reports the pick', () => {
    const onSelect = jest.fn();
    const cities = [
      summariseCity('Warsaw', makeResults([makeProperty()])),
      summariseCity('Lublin', []),
    ];

    render(
      <CityMarketMapLeaflet cities={cities} selected={null} onSelect={onSelect} />
    );

    expect(screen.getAllByTestId('marker')).toHaveLength(2);
    expect(screen.getAllByTestId('marker')[0].getAttribute('data-position')).toBe(
      '[52.2297,21.0122]'
    );
    screen.getAllByTestId('marker-click')[1].click();
    expect(onSelect).toHaveBeenCalledWith('Lublin');
  });

  it('filters the tile pane, so the tiles follow the dark theme', () => {
    const cities = [summariseCity('Warsaw', makeResults([makeProperty()]))];

    render(<CityMarketMapLeaflet cities={cities} selected={null} onSelect={() => {}} />);

    expect(getPaneMock).toHaveBeenCalledWith('tilePane');
  });
});
