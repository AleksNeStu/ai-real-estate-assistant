import { render, screen } from '@testing-library/react';

import { readSharedValuation } from '@/lib/api/server';
import { checkA11y } from '@/lib/axe-helper';
import type { SharedValuation } from '@/lib/types';

import SharedValuationPage, { generateMetadata } from '../page';

/** The page a seller opens from a message: no account, and nothing to press but the file. */

jest.mock('next-intl/server', () => ({
  getTranslations: async ({ namespace }: { namespace: string }) =>
    jest.requireMock('next-intl').useTranslations(namespace),
}));
jest.mock('@/lib/api/server', () => ({ readSharedValuation: jest.fn() }));

const params = Promise.resolve({ locale: 'en', token: 'secret' });
const report: SharedValuation = {
  city: 'Kraków',
  street: 'Długa',
  number: '5',
  area_sqm: 54.5,
  market: 'secondary',
  valued_on: '2026-12-23',
  located: true,
  estimate: 861_234,
  low: 742_000,
  high: 989_500,
  price_per_sqm: 15_802,
  used_count: 1,
  enough: 8,
  deeds: [
    {
      id: '1',
      address: 'Długa 1, Kraków',
      sold_on: '2026-11-03',
      area_sqm: 51,
      price: 780_000,
      price_per_sqm: 15_294,
      reference: 'Rep. A 1/2026',
      used: true,
    },
    {
      id: '2',
      address: 'Długa 2, Kraków',
      sold_on: '2026-10-03',
      area_sqm: 51,
      price: 780_000,
      price_per_sqm: 15_294,
      reference: '',
      used: false,
    },
  ],
  brand: { company: 'Dom i Klucz', person: 'Anna', phone: '+48 600', email: 'a@x.eu', has_logo: false },
};
const open = async (answer: Awaited<ReturnType<typeof readSharedValuation>>) => {
  jest.mocked(readSharedValuation).mockResolvedValue(answer);
  return render(await SharedValuationPage({ params }));
};

it('shows whose report it is, the number and the deeds it stands on', async () => {
  const { container } = await open(report);

  expect(screen.getByTestId('brand')).toHaveTextContent('Dom i KluczAnna+48 600a@x.eu');
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Długa 5, Kraków');
  expect(screen.getByTestId('estimate')).toHaveTextContent('861,234');
  expect(screen.getAllByTestId('used-deed')).toHaveLength(1);
  expect(screen.queryByTestId('spare-deed')).not.toBeInTheDocument();
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
  expect(screen.getByText('Download the PDF')).toHaveAttribute(
    'href',
    '/api/v1/valuations/shared/secret/pdf?language=en'
  );
  await checkA11y(container);
});

it('has no head when nobody wrote one', async () => {
  await open({ ...report, brand: { has_logo: false } });

  expect(screen.queryByTestId('brand')).not.toBeInTheDocument();
});

it.each([
  ['missing' as const, 'Ask the agent who sent it for a new one.'],
  ['unreachable' as const, 'Please try again in a minute.'],
])('says what to do when there is no report: %s', async (answer, words) => {
  await open(answer);

  expect(screen.getByText(new RegExp(words))).toBeInTheDocument();
});

it('is nobody elses page: no search engine, no referrer', async () => {
  const metadata = await generateMetadata({ params });

  expect(metadata.robots).toEqual({ index: false, follow: false });
  expect(metadata.referrer).toBe('no-referrer');
});
