import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { AnalyticsConsole } from '../analytics-console';

/**
 * The tools of the assistant, in one console.
 *
 * The console shows one tool at a time - the prototype puts the five
 * calculators behind a row of tabs - so the test covers the tab row and the
 * switch between two tools.
 */
jest.mock('@/components/analytics/mortgage-calculator', () => ({
  MortgageCalculator: () => <div data-testid="mortgage-calculator">Mortgage</div>,
}));

jest.mock('@/components/analytics/investment-analyzer', () => ({
  InvestmentAnalyzer: () => <div data-testid="investment-analyzer">Investment</div>,
}));

jest.mock('@/components/analytics/advanced-investment-analyzer', () => ({
  AdvancedInvestmentAnalyzer: () => <div data-testid="advanced-analyzer">Advanced</div>,
}));

jest.mock('@/components/analytics/portfolio-analyzer', () => ({
  PortfolioAnalyzer: () => <div data-testid="portfolio-analyzer">Portfolio</div>,
}));

jest.mock('@/components/analytics/rent-vs-buy-calculator', () => ({
  RentVsBuyCalculator: () => <div data-testid="rent-vs-buy-calculator">Rent vs buy</div>,
}));

describe('AnalyticsConsole', () => {
  it('names the five tools in the tab row', () => {
    render(<AnalyticsConsole />);

    expect(screen.getByRole('tab', { name: 'Mortgage' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Investment analyzer' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Advanced analyzer' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Portfolio analyzer' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Rent vs buy' })).toBeInTheDocument();
  });

  it('opens on the first tool', async () => {
    render(<AnalyticsConsole />);

    await waitFor(() => {
      expect(screen.getByTestId('mortgage-calculator')).toBeInTheDocument();
    });
    expect(screen.getByRole('tab', { name: 'Mortgage' })).toHaveAttribute('aria-selected', 'true');
  });

  it('shows one tool at a time', async () => {
    render(<AnalyticsConsole />);

    await waitFor(() => {
      expect(screen.getByTestId('mortgage-calculator')).toBeInTheDocument();
    });
    expect(screen.queryByTestId('investment-analyzer')).not.toBeInTheDocument();
  });

  it('switches to the tool the tab names', async () => {
    render(<AnalyticsConsole />);

    await waitFor(() => {
      expect(screen.getByTestId('mortgage-calculator')).toBeInTheDocument();
    });

    // The shared tabs activate on pointer down, the way a native tab does.
    fireEvent.mouseDown(screen.getByRole('tab', { name: 'Investment analyzer' }), { button: 0 });

    await waitFor(() => {
      expect(screen.getByTestId('investment-analyzer')).toBeInTheDocument();
    });
    expect(screen.queryByTestId('mortgage-calculator')).not.toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Investment analyzer' })).toHaveAttribute(
      'aria-selected',
      'true'
    );
  });

  it('adds no second title above the calculator', () => {
    render(<AnalyticsConsole />);

    // The page header carries the note and each calculator carries its own
    // title; the console repeats neither.
    expect(
      screen.queryByText('deterministic · no model needed · prices in the deployment currency')
    ).not.toBeInTheDocument();
    // The only heading the console adds is the outline level between the page
    // head (h1) and the calculator's title (h3) - read by assistive technology,
    // never drawn.
    const sectionHeading = screen.getByRole('heading', { level: 2, name: 'Mortgage' });
    expect(sectionHeading).toHaveClass('sr-only');
  });

  it('draws the tabs with the shared primitive: one panel, named by its tab', () => {
    render(<AnalyticsConsole />);

    const tab = screen.getByRole('tab', { name: 'Mortgage' });
    const panel = screen.getByRole('tabpanel');
    expect(tab).toHaveAttribute('aria-controls', panel.id);
    expect(panel).toHaveAttribute('aria-labelledby', tab.id);
  });
});
