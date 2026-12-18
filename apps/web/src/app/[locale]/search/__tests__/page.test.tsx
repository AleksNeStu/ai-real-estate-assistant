import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import SearchPage from '../page';
import { searchProperties, exportPropertiesBySearch } from '@/lib/api';

jest.mock('@/lib/api', () => {
  class MockApiError extends Error {
    constructor(
      message: string,
      public status: number,
      public request_id?: string
    ) {
      super(message);
      this.name = 'ApiError';
    }
  }
  return {
    searchProperties: jest.fn(),
    exportPropertiesBySearch: jest.fn(),
    ApiError: MockApiError,
  };
});

jest.mock('@/components/search/property-map', () => ({
  __esModule: true,
  default: ({ points }: { points: unknown[] }) => (
    <div data-testid="property-map" data-provider="leaflet">
      {points.length}
    </div>
  ),
}));

// The default provider is the MapLibre map; the page tests stand it in with
// the same test id the Leaflet mock uses so the assertions are provider-blind.
jest.mock('@/components/search/property-map-maplibre', () => ({
  __esModule: true,
  default: ({
    points,
    onUnavailable,
  }: {
    points: unknown[];
    onUnavailable?: () => void;
  }) => (
    <div data-testid="property-map" data-provider="maplibre">
      {points.length}
      <button type="button" data-testid="maplibre-unavailable" onClick={() => onUnavailable?.()}>
        unavailable
      </button>
    </div>
  ),
}));

// Mock dynamic imports used by search page
jest.mock('@/components/search/property-mapbox-map', () => ({
  __esModule: true,
  default: () => <div data-testid="property-mapbox-map">Mapbox</div>,
}));

jest.mock('@/components/search/map-controls', () => ({
  __esModule: true,
  default: () => null,
  DEFAULT_CLUSTER_OPTIONS: {},
}));

jest.mock('@/components/property', () => ({
  HeartButton: ({ propertyId }: { propertyId: string }) => (
    <button data-testid={`heart-${propertyId}`}>Heart</button>
  ),
  ListingGenerator: ({ propertyId }: { propertyId: string; compact?: boolean }) => (
    <div data-testid={`listing-${propertyId}`}>Listing</div>
  ),
  // The search surface renders the shared property card; the mock mirrors
  // the parts of it the page tests assert on.
  PropertyCard: ({
    property,
    footer,
  }: {
    property: {
      id: string;
      title?: string;
      price?: number;
      city?: string;
      country?: string;
      rooms?: number;
      bathrooms?: number;
      area_sqm?: number;
    };
    footer?: React.ReactNode;
  }) => (
    <article data-testid={`property-card-${property.id}`}>
      <h3>{property.title || 'Untitled Property'}</h3>
      <div>{property.price ? `$${property.price.toLocaleString()}` : 'Price on request'}</div>
      <div>{[property.city, property.country].filter(Boolean).join(', ')}</div>
      {property.area_sqm ? <div>{`${property.area_sqm} m²`}</div> : null}
      {property.id ? <button data-testid={`heart-${property.id}`}>Heart</button> : null}
      {footer}
    </article>
  ),
}));

jest.mock('@/components/search/relevance-rating', () => ({
  RelevanceRating: ({ propertyId }: { propertyId: string }) => (
    <div data-testid={`rating-${propertyId}`}>Rating</div>
  ),
}));

jest.mock('@/components/search/save-search-button', () => ({
  SaveSearchButton: () => null,
}));

jest.mock('@/components/search/preset-selector', () => ({
  PresetSelector: () => null,
}));

jest.mock('@/components/search/geo-draw-control', () => ({
  // Empty mock for polygon types
}));

jest.mock('@/lib/geo-validation', () => ({
  validatePolygon: () => ({ valid: true }),
  serializePolygonToUrl: () => '',
  deserializePolygonFromUrl: () => null,
}));

jest.mock('@/components/search/property-map-utils', () => ({
  extractMapPoints: (results: Record<string, unknown>[]) =>
    results.map((r) => {
      const p = r.property as Record<string, unknown> | undefined;
      return {
        id: p?.id,
        title: p?.title,
        lat: p?.latitude,
        lon: p?.longitude,
        price: p?.price,
      };
    }),
}));

jest.mock('@/lib/logger', () => ({
  info: jest.fn(),
  warn: jest.fn(),
}));

const mockSearchProperties = searchProperties as jest.Mock;
const mockExport = exportPropertiesBySearch as jest.Mock;

describe('SearchPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    Object.defineProperty(globalThis.URL, 'createObjectURL', {
      value: jest.fn(() => 'blob:test'),
      configurable: true,
    });
    Object.defineProperty(globalThis.URL, 'revokeObjectURL', {
      value: jest.fn(),
      configurable: true,
    });
    jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  it('renders search interface', () => {
    render(<SearchPage />);
    expect(screen.getByText('Find your property')).toBeInTheDocument();
    expect(screen.getByLabelText('Search query')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /search/i })).toBeInTheDocument();
  });

  it('shows neutral state before the first search', () => {
    render(<SearchPage />);
    expect(screen.getByText('Start Your Property Search')).toBeInTheDocument();
    expect(
      screen.getByText(/Enter a search query to explore thousands of property listings/)
    ).toBeInTheDocument();
  });

  it('handles search submission', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        {
          property: {
            id: '1',
            title: 'Modern Apartment',
            price: 500000,
            city: 'Downtown',
            country: 'US',
            rooms: 2,
            bathrooms: 2,
            latitude: 40.0,
            longitude: -74.0,
          },
          score: 0.9,
        },
      ],
      count: 1,
    });

    render(<SearchPage />);

    const input = screen.getByLabelText('Search query');
    const searchButton = screen.getByRole('button', { name: /search/i });

    fireEvent.change(input, { target: { value: 'Downtown' } });
    fireEvent.click(searchButton);

    expect(searchButton).toBeDisabled();

    await waitFor(() => {
      expect(screen.getByText('Modern Apartment')).toBeInTheDocument();
      // A listing that names no currency is priced in the catalogue's (PLN);
      // the old expectation of dollars encoded the defect.
      expect(screen.getByText(/PLN\s500,000/)).toBeInTheDocument();
      expect(screen.getByText('Downtown, US')).toBeInTheDocument();
    });
  });

  it('toggles between list and map views', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        {
          property: {
            id: '1',
            title: 'A',
            city: 'Warsaw',
            country: 'PL',
            latitude: 52.23,
            longitude: 21.01,
          },
          score: 0.9,
        },
      ],
      count: 1,
    });

    render(<SearchPage />);
    fireEvent.change(screen.getByLabelText('Search query'), { target: { value: 'Test' } });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText('A')).toBeInTheDocument();
    });

    // The map is a pane of the route, so it is there from the start. The
    // switch narrows the route down to the list.
    expect(screen.getByTestId('property-map')).toHaveTextContent('1');
    fireEvent.click(screen.getByRole('button', { name: 'List' }));
    expect(screen.queryByTestId('property-map')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Map' }));
    expect(await screen.findByTestId('property-map')).toHaveTextContent('1');
  });

  it('falls back to the Leaflet map when MapLibre reports WebGL is unavailable', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        {
          property: {
            id: '1',
            title: 'A',
            city: 'Warsaw',
            country: 'PL',
            latitude: 52.23,
            longitude: 21.01,
          },
          score: 0.9,
        },
      ],
      count: 1,
    });

    render(<SearchPage />);
    fireEvent.change(screen.getByLabelText('Search query'), { target: { value: 'Test' } });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByTestId('property-map')).toHaveAttribute('data-provider', 'maplibre');
    });

    fireEvent.click(screen.getByTestId('maplibre-unavailable'));

    await waitFor(() => {
      expect(screen.getByTestId('property-map')).toHaveAttribute('data-provider', 'leaflet');
    });
  });

  it('sends filters and sorting in the search payload', async () => {
    mockSearchProperties.mockResolvedValueOnce({ results: [], count: 0 });

    render(<SearchPage />);

    fireEvent.change(screen.getByLabelText('Search query'), { target: { value: 'Test' } });
    // Use the actual aria-label values from the source
    fireEvent.change(screen.getByLabelText('Min Price'), { target: { value: '100' } });
    fireEvent.change(screen.getByLabelText('Max Price'), { target: { value: '200' } });
    fireEvent.change(screen.getByLabelText('Minimum Rooms'), { target: { value: '2' } });
    fireEvent.change(screen.getByLabelText('Property Type'), { target: { value: 'apartment' } });
    fireEvent.change(screen.getByLabelText('Sort By'), { target: { value: 'price' } });
    fireEvent.change(screen.getByLabelText('Order'), { target: { value: 'asc' } });

    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(mockSearchProperties).toHaveBeenCalledWith({
        query: 'Test',
        limit: 20,
        sort_by: 'price',
        sort_order: 'asc',
        filters: {
          min_price: 100,
          max_price: 200,
          rooms: 2,
          property_type: 'apartment',
        },
      });
    });
  });

  it('validates min and max price before searching', async () => {
    render(<SearchPage />);

    fireEvent.change(screen.getByLabelText('Search query'), { target: { value: 'Test' } });
    fireEvent.change(screen.getByLabelText('Min Price'), { target: { value: '300' } });
    fireEvent.change(screen.getByLabelText('Max Price'), { target: { value: '200' } });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText('Min price cannot be greater than max price.')).toBeInTheDocument();
    });
    expect(mockSearchProperties).not.toHaveBeenCalled();
  });

  it('shows query validation when submitting with an empty query', async () => {
    render(<SearchPage />);

    fireEvent.submit(screen.getByRole('search'));

    await waitFor(() => {
      expect(screen.getByText('Please enter a search query.')).toBeInTheDocument();
    });
    expect(mockSearchProperties).not.toHaveBeenCalled();
  });

  it('displays no results message', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [],
      count: 0,
    });

    render(<SearchPage />);

    const input = screen.getByLabelText('Search query');
    const searchButton = screen.getByRole('button', { name: /search/i });

    fireEvent.change(input, { target: { value: 'Nowhere' } });
    fireEvent.click(searchButton);

    await waitFor(() => {
      expect(screen.getByText('No Results Found')).toBeInTheDocument();
    });
  });

  it('displays error message on failure', async () => {
    mockSearchProperties.mockRejectedValueOnce(new Error('API Error'));

    render(<SearchPage />);

    const input = screen.getByLabelText('Search query');
    const searchButton = screen.getByRole('button', { name: /search/i });

    fireEvent.change(input, { target: { value: 'Error' } });
    fireEvent.click(searchButton);

    await waitFor(() => {
      expect(screen.getByText('Failed to perform search. Please try again.')).toBeInTheDocument();
    });
  });

  it('handles missing property details', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        {
          property: {
            id: '2',
            city: 'Unknown',
            // Missing title, price, rooms, bathrooms, area_sqm
          },
          score: 0.8,
        },
      ],
      count: 1,
    });

    render(<SearchPage />);

    const input = screen.getByLabelText('Search query');
    const searchButton = screen.getByRole('button', { name: /search/i });

    fireEvent.change(input, { target: { value: 'Cheap' } });
    fireEvent.click(searchButton);

    await waitFor(() => {
      expect(screen.getByText('Untitled Property')).toBeInTheDocument();
      expect(screen.getByText('Price on request')).toBeInTheDocument();
    });
  });

  it('handles missing id and renders area', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        {
          property: {
            city: 'Anywhere',
            country: 'US',
            area_sqm: 55,
          },
          score: 0.8,
        },
      ],
      count: 1,
    });

    render(<SearchPage />);

    const input = screen.getByLabelText('Search query');
    const searchButton = screen.getByRole('button', { name: /search/i });

    fireEvent.change(input, { target: { value: 'Area' } });
    fireEvent.click(searchButton);

    await waitFor(() => {
      expect(screen.getByText('55 m²')).toBeInTheDocument();
    });
  });

  it('exports results using selected format', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        { property: { id: '1', title: 'A', city: 'X', country: 'US', price: 10 }, score: 0.9 },
      ],
      count: 1,
    });
    const blob = new Blob(['a'], { type: 'text/csv' });
    mockExport.mockResolvedValueOnce({ filename: 'properties_test.csv', blob });

    render(<SearchPage />);
    const input = screen.getByLabelText('Search query');
    fireEvent.change(input, { target: { value: 'Test' } });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText('A')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Export Format'), { target: { value: 'csv' } });
    const exportBtn = screen.getByRole('button', { name: /export/i });
    fireEvent.click(exportBtn);

    await waitFor(() => {
      expect(mockExport).toHaveBeenCalled();
    });
  });

  it('shows export error on failure', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        { property: { id: '1', title: 'A', city: 'X', country: 'US', price: 10 }, score: 0.9 },
      ],
      count: 1,
    });
    mockExport.mockRejectedValueOnce(new Error('Export failed'));

    render(<SearchPage />);
    fireEvent.change(screen.getByLabelText('Search query'), { target: { value: 'Test' } });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText('A')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Export Format'), { target: { value: 'csv' } });
    fireEvent.click(screen.getByRole('button', { name: /export/i }));
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/Failed to export/);
    });
  });
  it('offers the enhanced map only where a Mapbox token exists', async () => {
    const previous = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
    delete process.env.NEXT_PUBLIC_MAPBOX_TOKEN;

    try {
      mockSearchProperties.mockResolvedValueOnce({
        results: [
          {
            property: {
              id: '1',
              title: 'Modern Apartment',
              price: 500000,
              city: 'Downtown',
              country: 'US',
              rooms: 2,
              bathrooms: 2,
              latitude: 40.0,
              longitude: -74.0,
            },
            score: 0.9,
          },
        ],
        count: 1,
      });

      render(<SearchPage />);
      fireEvent.change(screen.getByLabelText('Search query'), {
        target: { value: 'Downtown' },
      });
      fireEvent.click(screen.getByRole('button', { name: /search/i }));

      await waitFor(() => {
        expect(screen.getByTestId('property-map')).toBeInTheDocument();
      });

      // Without a token the enhanced map is not offered: Mapbox refuses to
      // serve its style without one, and the visitor would get a grey
      // rectangle instead of a map.
      expect(screen.queryByLabelText('Use Mapbox')).not.toBeInTheDocument();
      expect(screen.queryByTestId('property-mapbox-map')).not.toBeInTheDocument();
    } finally {
      if (previous === undefined) {
        delete process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
      } else {
        process.env.NEXT_PUBLIC_MAPBOX_TOKEN = previous;
      }
    }
  });

  it('offers the enhanced map where a Mapbox token exists', async () => {
    const previous = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
    process.env.NEXT_PUBLIC_MAPBOX_TOKEN = 'pk.test-token';

    try {
      mockSearchProperties.mockResolvedValueOnce({
        results: [
          {
            property: {
              id: '1',
              title: 'Modern Apartment',
              price: 500000,
              city: 'Downtown',
              country: 'US',
              rooms: 2,
              bathrooms: 2,
              latitude: 40.0,
              longitude: -74.0,
            },
            score: 0.9,
          },
        ],
        count: 1,
      });

      render(<SearchPage />);
      fireEvent.change(screen.getByLabelText('Search query'), {
        target: { value: 'Downtown' },
      });
      fireEvent.click(screen.getByRole('button', { name: /search/i }));

      await waitFor(() => {
        expect(screen.getByTestId('property-map')).toBeInTheDocument();
      });

      expect(screen.getByLabelText('Use Mapbox')).toBeInTheDocument();
    } finally {
      if (previous === undefined) {
        delete process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
      } else {
        process.env.NEXT_PUBLIC_MAPBOX_TOKEN = previous;
      }
    }
  });

  it('puts the map after the results, so both widths show the same order', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        {
          property: {
            id: '1',
            title: 'Modern Apartment',
            price: 500000,
            city: 'Downtown',
            country: 'US',
            rooms: 2,
            bathrooms: 2,
            latitude: 40.0,
            longitude: -74.0,
          },
          score: 0.9,
        },
      ],
      count: 1,
    });

    render(<SearchPage />);
    fireEvent.change(screen.getByLabelText('Search query'), {
      target: { value: 'Downtown' },
    });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByTestId('property-map')).toBeInTheDocument();
    });

    // The map is the last pane: on a desktop it is the third column, on a
    // phone it stands under the results. The order is the same in both, so
    // the toggle means the same thing at every width.
    const results = screen.getByTestId('search-results');
    const map = screen.getByTestId('search-map');
    expect(results.compareDocumentPosition(map) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('offers the next page of the ledger and asks for more of the ranking', async () => {
    const page = Array.from({ length: 20 }, (_, index) => ({
      property: {
        id: String(index),
        title: `Flat ${index}`,
        price: 1000 + index,
        city: 'Downtown',
        country: 'US',
      },
      score: 0.5,
    }));
    mockSearchProperties.mockResolvedValue({ results: page, count: page.length });

    render(<SearchPage />);
    fireEvent.change(screen.getByLabelText('Search query'), {
      target: { value: 'Downtown' },
    });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText('Flat 0')).toBeInTheDocument();
    });

    // The ledger holds twenty rows to a page.
    expect(mockSearchProperties).toHaveBeenCalledWith(expect.objectContaining({ limit: 20 }));

    // The page is full, so there may be more of the ranking.
    fireEvent.click(screen.getByTestId('search-load-more'));

    await waitFor(() => {
      expect(mockSearchProperties).toHaveBeenLastCalledWith(expect.objectContaining({ limit: 40 }));
    });
  });

  it('offers no next page when the ranking is exhausted', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        {
          property: {
            id: '1',
            title: 'Modern Apartment',
            price: 500000,
            city: 'Downtown',
            country: 'US',
          },
          score: 0.9,
        },
      ],
      count: 1,
    });

    render(<SearchPage />);
    fireEvent.change(screen.getByLabelText('Search query'), {
      target: { value: 'Downtown' },
    });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText('Modern Apartment')).toBeInTheDocument();
    });

    expect(screen.queryByTestId('search-load-more')).not.toBeInTheDocument();
  });

  it('draws the chips the server applied, not a city guessed from the rows', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [
        {
          property: { id: '1', title: 'Flat', price: 400000, city: 'Kraków', currency: 'PLN' },
          score: 0.9,
        },
        {
          property: { id: '2', title: 'Flat 2', price: 420000, city: 'Kraków', currency: 'PLN' },
          score: 0.8,
        },
      ],
      count: 2,
      parsed: {
        city: null,
        unmatched_location: null,
        min_price: null,
        max_price: 500000,
        rooms: 2,
        property_type: null,
        listing_type: 'sale',
      },
    });

    render(<SearchPage />);
    fireEvent.change(screen.getByLabelText('Search query'), {
      target: { value: '2 rooms under 500k' },
    });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() => expect(screen.getByText('rooms ≥ 2')).toBeInTheDocument());
    expect(screen.getByText('listing = sale')).toBeInTheDocument();
    expect(screen.getByText(/price ≤ PLN\s500,000/)).toBeInTheDocument();
    // The rows are all in Kraków, but the server applied no city.
    expect(screen.queryByText('city = Kraków')).not.toBeInTheDocument();
  });

  it('says that a place outside the catalogue is not in it', async () => {
    mockSearchProperties.mockResolvedValueOnce({
      results: [],
      count: 0,
      parsed: {
        city: null,
        unmatched_location: 'Rome',
        min_price: null,
        max_price: null,
        rooms: null,
        property_type: null,
        listing_type: null,
      },
    });

    render(<SearchPage />);
    fireEvent.change(screen.getByLabelText('Search query'), {
      target: { value: 'flat in Rome' },
    });
    fireEvent.click(screen.getByRole('button', { name: /search/i }));

    await waitFor(() =>
      expect(screen.getByText('Rome is not in this catalogue')).toBeInTheDocument()
    );
    expect(screen.queryByText('No Results Found')).not.toBeInTheDocument();
  });

  it('offers no example in a city the catalogue never held', () => {
    render(<SearchPage />);
    expect(screen.queryByText(/Madrid/)).not.toBeInTheDocument();
    expect(screen.queryByText(/\$500,000/)).not.toBeInTheDocument();
  });
});
