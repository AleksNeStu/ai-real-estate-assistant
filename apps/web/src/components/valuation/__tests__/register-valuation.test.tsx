import { render, screen } from '@testing-library/react';

import { RegisterValuation } from '../register-valuation';
import type { ValuationResponse } from '@/lib/api/tools';

const base: ValuationResponse = {
  estimated_value: 650000,
  currency: '',
  source: 'register',
  confidence: 'medium',
  sample_size: 24,
  comparison_area: 'Kraków, Kazimierz',
  period_start: '2024-01-01',
  period_end: '2025-06-30',
  price_per_sqm_median: 15000,
  low: 600000,
  high: 700000,
  notes: [],
  comparables: [],
};

describe('RegisterValuation', () => {
  it('translates the confidence and takes the deployment currency', () => {
    render(<RegisterValuation result={base} />);

    expect(screen.getByText('Medium')).toBeInTheDocument();
    expect(screen.queryByText('medium')).not.toBeInTheDocument();
    expect(screen.getByTestId('register-valuation')).toHaveTextContent('PLN');
    expect(screen.getByTestId('register-valuation')).not.toHaveTextContent('€');
  });

  it('shows a dash and the reason when there is no estimate', () => {
    render(
      <RegisterValuation
        result={{ ...base, estimated_value: null as unknown as number, low: null, high: null }}
      />
    );

    expect(screen.getByText('—')).toBeInTheDocument();
    expect(
      screen.getByText('Not enough registered sales to estimate a value.')
    ).toBeInTheDocument();
    expect(screen.queryByText(/NaN/)).not.toBeInTheDocument();
  });
});
