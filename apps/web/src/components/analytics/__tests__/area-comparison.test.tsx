import { act, fireEvent, render, screen } from '@testing-library/react';

import { AreaComparisonComponent as AreaComparison } from '../area-comparison';
import { compareAreas } from '@/lib/api';
import { ApiError } from '@/lib/api/client';

jest.mock('@/lib/api', () => {
  const client = jest.requireActual('@/lib/api/client');
  return { compareAreas: jest.fn(), ApiError: client.ApiError };
});

const mockCompare = compareAreas as jest.Mock;

async function compare(first: string, second: string) {
  render(<AreaComparison />);
  fireEvent.change(screen.getAllByRole('textbox')[0], { target: { value: first } });
  fireEvent.change(screen.getAllByRole('textbox')[1], { target: { value: second } });
  await act(async () => {
    fireEvent.click(screen.getByRole('button'));
  });
}

const area = (city: string, overrides = {}) => ({
  city,
  property_count: 3,
  avg_price: null,
  median_price: null,
  amenity_availability: {},
  currency: 'PLN',
  ...overrides,
});

describe('AreaComparison', () => {
  it('names the place the catalogue does not hold on a 404', async () => {
    mockCompare.mockRejectedValue(new ApiError("City 'Atlantis' not found", 404));

    await compare('Kraków', 'Atlantis');

    expect(screen.getByText('Atlantis is not in this catalogue.')).toBeInTheDocument();
  });

  it('shows a missing price as a dash with a reason and no difference', async () => {
    mockCompare.mockResolvedValue({
      area1: area('Kraków'),
      area2: area('Warsaw', { median_price: 900000 }),
      price_difference: null,
      price_difference_percent: null,
      cheaper_area: null,
      more_properties_area: null,
      comparison_timestamp: '2026-12-06T00:00:00Z',
    });

    await compare('Kraków', 'Warsaw');

    expect(screen.getAllByText('— not enough data').length).toBeGreaterThan(0);
    expect(screen.queryByText(/NaN|null/)).not.toBeInTheDocument();
  });

  it('does not turn an amenity nobody states into zero percent', async () => {
    mockCompare.mockResolvedValue({
      area1: area('Kraków', { amenity_availability: { garden: 40 } }),
      area2: area('Warsaw', { amenity_availability: { pool: 10 } }),
      price_difference: null,
      price_difference_percent: null,
      cheaper_area: null,
      more_properties_area: null,
      comparison_timestamp: '2026-12-06T00:00:00Z',
    });

    await compare('Kraków', 'Warsaw');

    expect(screen.getByText('40% / –')).toBeInTheDocument();
    expect(screen.getByText('– / 10%')).toBeInTheDocument();
  });
});
