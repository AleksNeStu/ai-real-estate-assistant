import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import CityOverviewPage from '../city-overview-view';

// The map is a pane of its own: the test does not drive Leaflet, it checks
// that the route draws one and hands the pick back.
jest.mock('@/components/market-trends/city-market-map', () => ({
  __esModule: true,
  default: ({
    cities,
    onSelect,
    salePoints,
  }: {
    cities: Array<{ city: string }>;
    onSelect: (city: string) => void;
    salePoints?: unknown[];
  }) => (
    <div
      data-testid="city-market-map"
      data-cities={cities.length}
      data-sale-points={salePoints?.length ?? 0}
    >
      <button type="button" onClick={() => onSelect(cities[0]?.city ?? '')}>
        Test Marker
      </button>
    </div>
  ),
}));

jest.mock('@/lib/api/search', () => ({
  getCatalogueStats: jest.fn(),
  getCitySaleListings: jest.fn(),
}));

import { getCatalogueStats, getCitySaleListings } from '@/lib/api/search';

const mockStats = getCatalogueStats as jest.Mock;
const mockSales = getCitySaleListings as jest.Mock;

const SALE_LISTINGS = {
  city: 'Warsaw',
  currency: 'PLN',
  listings: [
    { id: 's1', price: 400000, lat: 52.23, lon: 21.01, title: 'Cheap flat' },
    { id: 's2', price: 600000, lat: 52.24, lon: 21.02, title: 'Mid flat' },
    { id: 's3', price: 900000, lat: 52.25, lon: 21.03, title: 'Dear flat' },
  ],
};

/** A catalogue that reports sales and rents apart (the split contract). */
const SPLIT = {
  total: 7,
  agents: 2,
  currencies: ['PLN'],
  cities: [
    {
      name: 'Warsaw',
      count: 5,
      currency: 'PLN',
      sale: {
        count: 3,
        median_price: 912000,
        median_price_per_sqm: 17500,
        min_price: 389000,
        max_price: 2450000,
      },
      rent: { count: 2, median_rent: 4100 },
      period: { from: '2026-01-01', to: '2026-11-30' },
    },
    {
      name: 'Kraków',
      count: 2,
      currency: 'PLN',
      sale: null,
      rent: { count: 2, median_rent: 3600 },
    },
  ],
};

/** A catalogue that reports only the count (the server before the split). */
const COUNT_ONLY = {
  total: 1,
  agents: 1,
  currencies: ['PLN'],
  cities: [{ name: 'Warsaw', count: 1 }],
};

describe('CityOverviewPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockSales.mockResolvedValue({ city: 'Warsaw', currency: 'PLN', listings: [] });
  });

  it('reads the catalogue once and draws a row for every city', async () => {
    mockStats.mockResolvedValue(SPLIT);

    render(<CityOverviewPage />);

    await waitFor(() => expect(screen.getAllByTestId('city-row')).toHaveLength(8));
    expect(mockStats).toHaveBeenCalledTimes(1);
    expect(screen.getByText('City Overview')).toBeInTheDocument();
    expect(screen.getAllByText('Lublin').length).toBeGreaterThan(0);
    expect(screen.getByTestId('city-market-map')).toBeInTheDocument();
  });

  it('shows the sale median, the price per m², the sample and the rent apart', async () => {
    mockStats.mockResolvedValue(SPLIT);

    render(<CityOverviewPage />);

    await waitFor(() => expect(screen.getAllByTestId('city-row')).toHaveLength(8));
    const warsaw = screen
      .getAllByTestId('city-row')
      .find((row) => row.getAttribute('data-city') === 'Warsaw') as HTMLElement;
    expect(warsaw).toHaveTextContent('912K');
    expect(warsaw).toHaveTextContent('17,500');
    expect(warsaw).toHaveTextContent('4,100');
    // The detail opens on Warsaw: the median of the sales, not an average.
    expect(screen.getByText('median 912,000')).toBeInTheDocument();
    expect(screen.getByText('rent median 4,100 /mo')).toBeInTheDocument();
  });

  it('says a city with only rents has no sale price', async () => {
    mockStats.mockResolvedValue(SPLIT);

    render(<CityOverviewPage />);

    await waitFor(() => expect(screen.getAllByTestId('city-row')).toHaveLength(8));
    fireEvent.click(
      screen
        .getAllByTestId('city-row')
        .find((row) => row.getAttribute('data-city') === 'Krakow') as HTMLElement
    );
    expect(screen.getByText(/no sale listings in Kraków/)).toBeInTheDocument();
  });

  it('shows the count alone when the catalogue does not split sales and rents', async () => {
    mockStats.mockResolvedValue(COUNT_ONLY);

    render(<CityOverviewPage />);

    await waitFor(() => expect(screen.getAllByTestId('city-row')).toHaveLength(8));
    expect(screen.getAllByText(/does not report sales and rents apart/).length).toBeGreaterThan(0);
    expect(screen.queryByTestId('price-range')).not.toBeInTheDocument();
  });

  it('does not send a visitor to the administration for an empty city', async () => {
    mockStats.mockResolvedValue(SPLIT);

    render(<CityOverviewPage />);

    await waitFor(() => expect(screen.getAllByTestId('city-row')).toHaveLength(8));
    fireEvent.click(
      screen
        .getAllByTestId('city-row')
        .find((row) => row.getAttribute('data-city') === 'Lublin') as HTMLElement
    );
    expect(screen.getByText(/holds no listings in Lublin/)).toBeInTheDocument();
    expect(document.querySelector('a[href*="/admin"]')).toBeNull();
  });

  it('renders the error state when the catalogue does not answer', async () => {
    mockStats.mockRejectedValue(new Error('API Error'));

    render(<CityOverviewPage />);

    await waitFor(() => expect(screen.getByText('No City Data Available')).toBeInTheDocument());
  });
});


function mockTrackRect(element: HTMLElement) {
  Object.defineProperty(element, 'getBoundingClientRect', {
    configurable: true,
    value: () => ({
      left: 0,
      width: 1000,
      top: 0,
      height: 28,
      right: 1000,
      bottom: 28,
      toJSON: () => ({}),
    }),
  });
}

describe('CityOverviewPage price-range slider', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockSales.mockResolvedValue(SALE_LISTINGS);
  });

  async function renderWithSales() {
    mockStats.mockResolvedValue(SPLIT);
    render(<CityOverviewPage />);
    await waitFor(() => expect(screen.getAllByTestId('city-row')).toHaveLength(8));
    await waitFor(() => expect(screen.getByTestId('price-range-min')).toBeInTheDocument());
  }

  it('loads the selected city sales and shows a real two-thumb slider', async () => {
    await renderWithSales();

    expect(mockSales).toHaveBeenCalledWith('Warsaw');
    expect(screen.getByTestId('price-range-track')).toBeInTheDocument();
    expect(screen.getByRole('slider', { name: 'Minimum price' })).toHaveAttribute(
      'aria-valuenow',
      '400000'
    );
    expect(screen.getByRole('slider', { name: 'Maximum price' })).toHaveAttribute(
      'aria-valuenow',
      '900000'
    );
    expect(screen.getByTestId('price-range-median')).toHaveTextContent('median 600,000');
    expect(screen.getByTestId('city-market-map')).toHaveAttribute('data-sale-points', '3');
  });

  it('filters the count, median, map pins and search link by keyboard, and resets', async () => {
    await renderWithSales();
    expect(screen.getByTestId('city-search-cta')).toHaveAttribute(
      'href',
      '/en/search?q=properties%20in%20Warsaw'
    );

    fireEvent.keyDown(screen.getByTestId('price-range-min'), { key: 'ArrowRight' });

    expect(screen.getByTestId('price-range-median')).toHaveTextContent('median 750,000');
    expect(screen.getByText(/2 sales/)).toBeInTheDocument();
    expect(screen.getByTestId('city-market-map')).toHaveAttribute('data-sale-points', '2');
    expect(screen.getByTestId('city-search-cta')).toHaveAttribute(
      'href',
      '/en/search?q=properties%20in%20Warsaw&min_price=405000&max_price=900000'
    );

    fireEvent.click(screen.getByTestId('price-range-reset'));
    expect(screen.getByTestId('price-range-median')).toHaveTextContent('median 600,000');
    expect(screen.getByTestId('city-market-map')).toHaveAttribute('data-sale-points', '3');
    expect(screen.getByTestId('city-search-cta')).toHaveAttribute(
      'href',
      '/en/search?q=properties%20in%20Warsaw'
    );
  });

  it('drags a thumb with the pointer and moves the nearest thumb on a track click', async () => {
    await renderWithSales();
    const track = screen.getByTestId('price-range-track');
    mockTrackRect(track);

    fireEvent.pointerDown(track, { clientX: 200, pointerId: 1 });
    expect(screen.getByTestId('price-range-min')).toHaveAttribute('aria-valuenow', '500000');
    expect(screen.getByTestId('price-range-median')).toHaveTextContent('median 750,000');

    fireEvent.pointerMove(track, { clientX: 800, pointerId: 1 });
    expect(screen.getByTestId('price-range-min')).toHaveAttribute('aria-valuenow', '800000');
    expect(screen.getByTestId('price-range-median')).toHaveTextContent('median 900,000');
    expect(screen.getByText(/1 sale/)).toBeInTheDocument();

    fireEvent.pointerUp(track, { clientX: 800, pointerId: 1 });
  });

  it('says when the range holds no sale and offers the reset', async () => {
    await renderWithSales();
    const track = screen.getByTestId('price-range-track');
    mockTrackRect(track);

    // Put the max thumb below the cheapest listing: the range [405k, 800k]
    // by first dragging the min thumb right, then the max thumb left.
    fireEvent.pointerDown(track, { clientX: 200, pointerId: 1 });
    fireEvent.pointerUp(track, { clientX: 200, pointerId: 1 });
    fireEvent.keyDown(screen.getByTestId('price-range-max'), { key: 'End' });
    expect(screen.getByTestId('price-range-max')).toHaveAttribute('aria-valuenow', '900000');

    fireEvent.pointerDown(track, { clientX: 990, pointerId: 2 });
    fireEvent.pointerMove(track, { clientX: 10, pointerId: 2 });
    fireEvent.pointerUp(track, { clientX: 10, pointerId: 2 });
    expect(screen.getByText(/No sales in this price range/)).toBeInTheDocument();
    expect(screen.getByTestId('price-range-reset')).toBeInTheDocument();
  });
});
