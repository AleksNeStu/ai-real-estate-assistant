import { render, screen, within } from '@testing-library/react';

import { FinalCta } from '@/components/landing/final-cta';
import { Hero } from '@/components/landing/hero';
import { HostedTier } from '@/components/landing/hosted-tier';
import { FeatureLedger } from '@/components/landing/feature-ledger';
import { metrics } from '@/lib/metrics';

// The sections are server components. The catalogue is read through the same
// mock the client components use, so these tests read the copy a visitor reads.
jest.mock('next-intl/server', () => jest.requireActual('../../../../__mocks__/next-intl'));

jest.mock('@/components/landing/walkthrough/walkthrough', () => ({
  Walkthrough: () => <div data-testid="walkthrough" />,
}));

/**
 * The first screen answers three questions: what this is, who it is for, and
 * what happens when the button is pressed.
 */
describe('the first screen', () => {
  beforeEach(async () => {
    render(await Hero({ locale: 'en' }));
  });

  it('is about the price analysis, for an estate agency', () => {
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(/price analysis/i);
    expect(screen.getByText(/estate agenc/i)).toBeInTheDocument();
  });

  it('asks for an address and opens the answer of the register without a script', () => {
    const form = screen.getByRole('button', { name: /what was paid/i }).closest('form')!;

    expect(form).toHaveAttribute('action', '/en/valuation');
    expect(form).toHaveAttribute('method', 'get');
    for (const [label, name] of [
      ['City', 'city'],
      ['Street', 'street'],
      ['Area, m²', 'area'],
    ]) {
      const field = within(form).getByLabelText(label);
      expect(field).toHaveAttribute('name', name);
      expect(field).toBeRequired();
    }
    expect(screen.getAllByRole('button')).toHaveLength(1);
  });

  it('says that the quick answer is not the full analysis', () => {
    // The accuracy beside the form was measured on the analysis of the
    // workspace. The page behind the button works out a plainer number.
    expect(screen.getByText(/quick answer/i)).toHaveTextContent(/full analysis/i);
  });

  it('publishes the accuracy it measured, and links to how', () => {
    const figures = screen.getByTestId('accuracy');

    expect(figures).toHaveTextContent('15.8%');
    expect(figures).toHaveTextContent('25,297');
    expect(figures).toHaveTextContent('167');
    expect(within(figures).getByRole('link')).toHaveAttribute(
      'href',
      '/en/metrics?from=hero_accuracy#accuracy'
    );
  });

  it('says what it is not, and where the register is silent', () => {
    const limit = screen.getByText(/licensed valuer/);
    expect(limit).toHaveTextContent(String(metrics.accuracy.counties_without_town));
    expect(limit).toHaveTextContent(String(metrics.accuracy.register_counties));
  });

  it('keeps the search one quiet step away', () => {
    expect(screen.getByRole('link', { name: /Looking for a flat/ })).toHaveAttribute(
      'href',
      '/en/search?from=hero_search'
    );
  });
});

it('the closing ask is the ask of the first screen', async () => {
  render(await FinalCta({ locale: 'en' }));

  const button = screen.getByRole('button', { name: /what was paid/i });
  expect(button.closest('form')).toHaveAttribute('action', '/en/valuation');
});

describe('the plans on the landing', () => {
  it('are two, and the paid one is planned', async () => {
    // The comparison under the plans is an async server component of its own.
    const { container } = render(await withoutComparison());
    const plans = container.querySelectorAll('ul > li[data-plan]');

    expect([...plans].map((plan) => plan.getAttribute('data-plan'))).toEqual(['free', 'hosted']);
    expect(plans[0]).toHaveTextContent('€0');
    expect(plans[1]).toHaveTextContent('planned');
    expect(plans[1]).toHaveTextContent('€22 a month');
    expect(plans[1]).toHaveTextContent('€18 a month when a year is paid at once');
    expect(plans[1]).toHaveTextContent('3 people');
    expect(plans[1]).toHaveTextContent('14 days');
  });
});

jest.mock('@/components/landing/compare-table', () => ({ CompareTable: () => null }));
const withoutComparison = () => HostedTier({ locale: 'en' });

it('the features begin with what an agency came for', async () => {
  render(await FeatureLedger({ locale: 'en' }));

  const [first, second] = screen.getAllByRole('link');
  expect(first).toHaveTextContent('Price analysis');
  expect(first).toHaveAttribute('href', expect.stringContaining('/en/workspace/valuations'));
  expect(second).toHaveTextContent(/workspace/i);
  expect(second).toHaveAttribute('href', expect.stringContaining('/en/workspace?'));
});
