import { render, screen } from '@testing-library/react';

import { MortgageEstimate } from '../MortgageEstimate';

describe('MortgageEstimate', () => {
  it('states its assumptions on the screen, not only in a tooltip', () => {
    render(<MortgageEstimate price={500000} currency="PLN" listingType="sale" locale="en" />);

    const estimate = screen.getByTestId('mortgage-estimate');
    expect(estimate).toHaveTextContent('20% down · 30 years · 6.5% fixed rate');
    expect(estimate).toHaveTextContent('PLN');
    expect(estimate).not.toHaveAttribute('title');
  });

  it('renders nothing for a rental', () => {
    const { container } = render(
      <MortgageEstimate price={3000} currency="PLN" listingType="rent" locale="en" />
    );

    expect(container).toBeEmptyDOMElement();
  });

  it('falls back to the deployment currency, not USD', () => {
    render(<MortgageEstimate price={500000} listingType="sale" locale="en" />);

    expect(screen.getByTestId('mortgage-estimate')).toHaveTextContent('PLN');
    expect(screen.getByTestId('mortgage-estimate')).not.toHaveTextContent('$');
  });

  it('renders nothing without a price', () => {
    const { container } = render(<MortgageEstimate price={null} listingType="sale" />);

    expect(container).toBeEmptyDOMElement();
  });
});
