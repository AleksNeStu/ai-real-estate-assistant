import { render, screen } from '@testing-library/react';

import { readSharedReport } from '@/lib/api/server';
import type { SharedCMAReport } from '@/lib/types';

import SharedReportPage, { generateMetadata } from '../page';

jest.mock('next-intl/server', () => ({
  getTranslations: async ({ namespace }: { namespace: string }) =>
    jest.requireMock('next-intl').useTranslations(namespace),
}));
jest.mock('@/lib/api/server', () => ({ readSharedReport: jest.fn() }));

const report: SharedCMAReport = {
  id: 'r1',
  status: 'completed',
  subject_address: 'ul. Testowa 1',
  subject_city: 'Kraków',
  subject_price: 660_000,
  subject_currency: 'PLN',
  comparables: [
    {
      property_id: 'flat-2',
      address: 'ul. Testowa 2',
      city: 'Kraków',
      similarity_score: 91.5,
      adjustments: [],
      adjusted_price: 612_000,
    },
  ],
  valuation: {
    estimated_value: 600_000,
    value_range_low: 540_000,
    value_range_high: 660_000,
    confidence_score: 0.7,
    price_per_sqm: 10_000,
  },
  created_at: '2026-12-20T10:00:00Z',
  expires_at: null,
};

const params = Promise.resolve({ locale: 'en', token: 'secret' });
const open = async (answer: Awaited<ReturnType<typeof readSharedReport>>) => {
  (readSharedReport as jest.Mock).mockResolvedValue(answer);
  render(await SharedReportPage({ params }));
};

it('shows the report and names the comparables by their address', async () => {
  await open(report);

  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('ul. Testowa 1');
  expect(screen.getByText('PLN 600,000')).toBeInTheDocument();
  expect(screen.getByText('+10.0%')).toBeInTheDocument();
  expect(screen.getByText('ul. Testowa 2, Kraków')).toBeInTheDocument();
});

it('says what to do when the link was turned off', async () => {
  await open('missing');

  expect(screen.getByText('This link does not open a report.')).toBeInTheDocument();
  expect(screen.getByText(/Ask the agent who sent it/)).toBeInTheDocument();
});

it('does not call an outage a dead link', async () => {
  await open('unreachable');

  expect(screen.getByText('The report cannot be opened right now.')).toBeInTheDocument();
});

it('keeps the page out of search engines and the link out of the referrer', async () => {
  (readSharedReport as jest.Mock).mockResolvedValue(report);

  const metadata = await generateMetadata({ params });

  expect(metadata.robots).toEqual({ index: false, follow: false });
  expect(metadata.referrer).toBe('no-referrer');
});
