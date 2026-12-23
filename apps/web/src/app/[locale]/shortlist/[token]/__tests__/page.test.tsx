import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { ApiError, reactToSharedProperty } from '@/lib/api';
import { readSharedShortlist } from '@/lib/api/server';
import { checkA11y } from '@/lib/axe-helper';

import SharedShortlistPage, { generateMetadata } from '../page';

/** The page a client opens from a message: no account, one question per listing. */

jest.mock('next-intl/server', () => ({
  getTranslations: async ({ namespace }: { namespace: string }) =>
    jest.requireMock('next-intl').useTranslations(namespace),
}));
jest.mock('@/lib/api/server', () => ({ readSharedShortlist: jest.fn() }));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  reactToSharedProperty: jest.fn(),
}));

const params = Promise.resolve({ locale: 'en', token: 'secret' });
const item = {
  id: 'i1',
  title: 'Bright flat',
  city: 'Kraków',
  price: 549_000,
  currency: 'PLN',
  photos: [],
};
const open = async (answer: Awaited<ReturnType<typeof readSharedShortlist>>) => {
  jest.mocked(readSharedShortlist).mockResolvedValue(answer);
  return render(await SharedShortlistPage({ params }));
};
const like = () => screen.getByRole('button', { name: 'I like it: Bright flat' });

beforeEach(() => jest.clearAllMocks());

it('lets the client say what they like and change their mind', async () => {
  jest
    .mocked(reactToSharedProperty)
    .mockImplementation(async (_token, _id, liked) => ({ ...item, liked }));
  const { container } = await open({ items: [{ ...item, liked: false }] });
  expect(like()).toHaveAttribute('aria-pressed', 'false');

  fireEvent.click(like());
  expect(await screen.findByText('Your agent sees this.')).toBeInTheDocument();
  expect(like()).toHaveAttribute('aria-pressed', 'true');
  expect(reactToSharedProperty).toHaveBeenCalledWith('secret', 'i1', true);
  await checkA11y(container);

  fireEvent.click(like());
  await waitFor(() => expect(like()).toHaveAttribute('aria-pressed', 'false'));
});

it('shows the cover, and all photos when asked', async () => {
  const photos = [
    { id: 'f1', kind: 'photo' as const, width: 1920, height: 1280 },
    { id: 'f2', kind: 'plan' as const, width: 800, height: 600 },
  ];
  const { container } = await open({ items: [{ ...item, photos, liked: false }] });
  const cover = screen.getByRole('img', { name: 'Bright flat: Photo 1' });
  expect(cover).toHaveAttribute('src', '/api/v1/shortlists/shared/secret/photos/f1?size=large');

  fireEvent.click(screen.getByRole('button', { name: 'All photos (2): Bright flat' }));
  const all = within(screen.getByRole('dialog'));
  expect(all.getAllByRole('img')).toHaveLength(2);
  expect(all.getByRole('img', { name: 'Bright flat: Floor plan' })).toBeInTheDocument();
  await checkA11y(container);
});

it('tells the facts a buyer asks about, and the day they were checked', async () => {
  await open({
    items: [
      {
        ...item,
        address: 'Długa',
        monthly_costs: 650,
        energy_rating: 'B',
        confirmed_on: '2026-12-21',
        liked: false,
      },
    ],
  });

  const flat = screen.getByTestId('shared-listing');
  expect(flat).toHaveTextContent('Długa, Kraków · monthly costs PLN 650 · energy class B');
  expect(flat).toHaveTextContent('Confirmed on 12/21/2026');
});

it('says when nothing is left in the list', async () => {
  await open({ items: [] });

  expect(screen.getByText('There are no listings in this list any more.')).toBeInTheDocument();
});

it('remembers the answer of last time', async () => {
  await open({ items: [{ ...item, liked: true }] });

  expect(like()).toHaveAttribute('aria-pressed', 'true');
});

it.each([
  [404, 'This link does not open a shortlist.'],
  [429, 'Too many requests in a short time. Wait a minute and try again.'],
])('does not pretend an answer went through (%s)', async (status, words) => {
  jest.mocked(reactToSharedProperty).mockRejectedValue(new ApiError('x', status));
  await open({ items: [{ ...item, liked: false }] });
  fireEvent.click(like());

  expect(await screen.findByRole('alert')).toHaveTextContent(words);
  expect(like()).toHaveAttribute('aria-pressed', 'false');
});

it.each([
  ['missing' as const, 'Ask the agent who sent it for a new one.'],
  ['unreachable' as const, 'Please try again in a minute.'],
])('says what to do when there is no list: %s', async (answer, words) => {
  await open(answer);

  expect(screen.getByText(new RegExp(words))).toBeInTheDocument();
});

it('is nobody elses page: no search engine, no referrer', async () => {
  const metadata = await generateMetadata({ params });

  expect(metadata.robots).toEqual({ index: false, follow: false });
  expect(metadata.referrer).toBe('no-referrer');
});
