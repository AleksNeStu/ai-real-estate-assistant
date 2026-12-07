import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import CityOverviewPage from '../page';

// The map is a pane of its own: the test does not drive Leaflet, it checks
// that the route draws one and hands the pick back.
jest.mock('@/components/market-trends/city-market-map', () => ({
  __esModule: true,
  default: ({
    cities,
    onSelect,
  }: {
    cities: Array<{ city: string }>;
    onSelect: (city: string) => void;
  }) => (
    <div data-testid="city-market-map" data-cities={cities.length}>
      <button type="button" onClick={() => onSelect(cities[0]?.city ?? '')}>
        Test Marker
      </button>
    </div>
  ),
}));

jest.mock('@/lib/api/search', () => ({
  getCatalogueStats: jest.fn(),
}));

import { getCatalogueStats } from '@/lib/api/search';

const mockStats = getCatalogueStats as jest.Mock;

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
