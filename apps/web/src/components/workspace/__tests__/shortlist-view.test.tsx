import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';

import { ApiError, getAgency, getShortlist, shareShortlist, stopSharingShortlist } from '@/lib/api';
import { checkA11y } from '@/lib/axe-helper';
import type { Shortlist } from '@/lib/types';

import { ShortlistView } from '../shortlist-view';

jest.mock('@/contexts/AuthContext', () => ({ useAuth: () => ({ user: { role: 'agent' } }) }));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  getAgency: jest.fn(),
  getShortlist: jest.fn(),
  shareShortlist: jest.fn(),
  stopSharingShortlist: jest.fn(),
}));

const LINK = 'http://localhost/en/shortlist/secret';
const shortlist: Shortlist = {
  id: 's1',
  name: 'Ewa',
  share_token: null,
  created_at: '2026-12-23T10:00:00Z',
  items: [
    {
      id: 'i1',
      liked: true,
      reacted_at: '2026-12-23T12:00:00Z',
      property: {
        id: 'p1',
        title: 'Bright flat',
        city: 'Kraków',
        price: 549_000,
        currency: 'PLN',
        photos: [{ id: 'f1', kind: 'photo', width: 800, height: 600 }],
      },
    },
    { id: 'i2', liked: false, property: { id: 'p2', title: 'House', city: 'Łódź', photos: [] } },
  ],
};

const writeText = jest.fn();

beforeEach(() => {
  jest.resetAllMocks();
  Object.assign(navigator, { clipboard: { writeText } });
  jest.mocked(getAgency).mockResolvedValue({ my_role: 'agent' } as never);
  jest.mocked(getShortlist).mockResolvedValue(shortlist);
  jest.mocked(shareShortlist).mockResolvedValue('secret');
});

it('shows what the client likes and what they did not answer about', async () => {
  const { container } = render(<ShortlistView id="s1" />);

  const [liked, silent] = await screen.findAllByTestId('shortlist-item');
  expect(liked).toHaveTextContent('The client likes it, 12/23/2026');
  expect(silent).toHaveTextContent('Price on request');
  expect(silent).toHaveTextContent('No answer yet');
  await checkA11y(container);
});

it('copies the link, shows it, and takes it back', async () => {
  render(<ShortlistView id="s1" />);
  fireEvent.click(await screen.findByRole('button', { name: 'Copy the link' }));

  expect(await screen.findByRole('button', { name: 'Copied' })).toBeInTheDocument();
  expect(writeText).toHaveBeenCalledWith(LINK);
  expect(screen.getByTestId('shortlist-link')).toHaveAttribute('href', LINK);

  fireEvent.click(screen.getByRole('button', { name: 'Take the link back' }));
  await waitFor(() => expect(screen.queryByTestId('shortlist-link')).not.toBeInTheDocument());
  expect(stopSharingShortlist).toHaveBeenCalledWith('s1');
});

it('leaves the link on the page when the browser keeps the clipboard to itself', async () => {
  writeText.mockRejectedValueOnce(new Error('denied'));
  render(<ShortlistView id="s1" />);
  fireEvent.click(await screen.findByRole('button', { name: 'Copy the link' }));

  expect(await screen.findByTestId('shortlist-link')).toHaveTextContent(LINK);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('keeps the link when it could not be taken back, and says so', async () => {
  jest.mocked(getShortlist).mockResolvedValue({ ...shortlist, share_token: 'secret' });
  jest.mocked(stopSharingShortlist).mockRejectedValue(new ApiError('x', 0));
  render(<ShortlistView id="s1" />);
  fireEvent.click(await screen.findByRole('button', { name: 'Take the link back' }));

  expect(await screen.findByRole('alert')).toBeInTheDocument();
  expect(screen.getByTestId('shortlist-link')).toBeInTheDocument();
});

it('asks again when the agent comes back to the page', async () => {
  render(<ShortlistView id="s1" />);
  await screen.findAllByText('No answer yet');
  const [first, second] = shortlist.items;
  jest
    .mocked(getShortlist)
    .mockResolvedValue({ ...shortlist, items: [first, { ...second, liked: true }] });

  await act(async () => {
    window.dispatchEvent(new Event('focus'));
  });

  expect(screen.queryByText('No answer yet')).not.toBeInTheDocument();
  expect(screen.getByText('The client likes it')).toBeInTheDocument();
});

it('says when everything in it was deleted', async () => {
  jest.mocked(getShortlist).mockResolvedValue({ ...shortlist, items: [] });
  render(<ShortlistView id="s1" />);

  expect(await screen.findByText('The listings of this shortlist were deleted.')).toBeVisible();
});

it('says when the shortlist cannot be opened', async () => {
  jest.mocked(getShortlist).mockRejectedValue(new ApiError('x', 404));
  render(<ShortlistView id="s1" />);

  expect(await screen.findByRole('alert')).toHaveTextContent('Nothing was found');
});

it('shows a viewer the link and lets them change nothing about it', async () => {
  jest.mocked(getAgency).mockResolvedValue({ my_role: 'viewer' } as never);
  jest.mocked(getShortlist).mockResolvedValue({ ...shortlist, share_token: 'secret' });
  render(<ShortlistView id="s1" />);

  expect(await screen.findByTestId('shortlist-link')).toHaveAttribute('href', LINK);
  await waitFor(() => expect(screen.queryByRole('button')).not.toBeInTheDocument());
});
