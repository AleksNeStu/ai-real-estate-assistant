import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { endOtherSessions, endSession, getOpenSessions } from '@/lib/api';

import { deviceName, OpenSessions } from '../open-sessions';

jest.mock('@/lib/api', () => ({
  endOtherSessions: jest.fn(),
  endSession: jest.fn(),
  getOpenSessions: jest.fn(),
}));

const WINDOWS =
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';
const IPHONE =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1';
const session = (id: string, user_agent: string | null, current = false) => ({
  id,
  user_agent,
  current,
  ip_address: '192.0.2.1',
  last_active_at: '2026-12-20T10:00:00Z',
});
const show = (...sessions: ReturnType<typeof session>[]) => {
  (getOpenSessions as jest.Mock).mockResolvedValue({ sessions, ends_within_minutes: 15 });
  render(<OpenSessions userEmail="anna@example.com" />);
};

beforeEach(() => jest.resetAllMocks());

it.each([
  [WINDOWS, 'Chrome, Windows'],
  [`${WINDOWS} Edg/131.0.0.0`, 'Edge, Windows'],
  [IPHONE, 'Safari, iPhone'],
  ['curl/8.0', ''],
  [null, ''],
])('names the device of %s', (userAgent, name) => {
  expect(deviceName(userAgent)).toBe(name);
});

it('marks this device and offers no way to end it here', async () => {
  show(session('1', WINDOWS, true), session('2', IPHONE));

  expect(await screen.findByText('This device')).toBeInTheDocument();
  expect(screen.getAllByRole('button')).toHaveLength(1);
  expect(
    screen.getByRole('button', { name: 'End the session on Safari, iPhone' })
  ).toBeInTheDocument();
});

it('ends one session and reads the list again', async () => {
  show(session('1', WINDOWS, true), session('2', IPHONE));

  fireEvent.click(await screen.findByRole('button', { name: /Safari, iPhone/ }));

  await waitFor(() => expect(getOpenSessions).toHaveBeenCalledTimes(2));
  expect(endSession).toHaveBeenCalledWith('2');
});

it('ends all others at once when there are several', async () => {
  show(session('1', WINDOWS, true), session('2', IPHONE), session('3', null));

  fireEvent.click(await screen.findByRole('button', { name: 'End all others' }));

  await waitFor(() => expect(endOtherSessions).toHaveBeenCalled());
});

it('says when a session was not ended', async () => {
  (endSession as jest.Mock).mockRejectedValue(new Error('down'));
  show(session('1', WINDOWS, true), session('2', IPHONE));

  fireEvent.click(await screen.findByRole('button', { name: /Safari, iPhone/ }));

  expect(await screen.findByRole('alert')).toHaveTextContent('The session was not ended');
});

it('says that the list is on its way', async () => {
  show(session('1', WINDOWS, true));

  expect(screen.getByText('Loading...')).toBeInTheDocument();
  expect(await screen.findByText('This device')).toBeInTheDocument();
  expect(screen.queryByText('Loading...')).not.toBeInTheDocument();
});

it('asks nothing for a visitor without an account', () => {
  render(<OpenSessions userEmail={null} />);

  expect(getOpenSessions).not.toHaveBeenCalled();
});
