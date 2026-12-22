import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { getNotificationSettings, sendTestLetter, updateNotificationSettings } from '@/lib/api';
import type { NotificationSettings as Settings } from '@/lib/types';

import { NotificationSettings } from '../notification-settings';

jest.mock('@/lib/api', () => ({
  getNotificationSettings: jest.fn(),
  updateNotificationSettings: jest.fn(),
  sendTestLetter: jest.fn(),
}));

const settings: Settings = {
  email_enabled: true,
  saved_search_enabled: true,
  new_listings_enabled: true,
  price_alerts_enabled: false,
  price_drop_threshold: 5,
  alert_frequency: 'daily',
  daily_digest_time: '08:00',
  weekly_digest_day: 'monday',
  quiet_hours_start: null,
  quiet_hours_end: null,
  unsubscribed_at: null,
};

beforeEach(() => {
  jest.resetAllMocks();
  (getNotificationSettings as jest.Mock).mockResolvedValue(settings);
  (updateNotificationSettings as jest.Mock).mockImplementation(async (changes) => ({
    ...settings,
    ...changes,
  }));
});

async function open(changes: Partial<Settings> = {}) {
  (getNotificationSettings as jest.Mock).mockResolvedValue({ ...settings, ...changes });
  render(<NotificationSettings userEmail="anna@example.com" />);
  await screen.findByLabelText('New listings');
}
const saved = () => (updateNotificationSettings as jest.Mock).mock.calls[0][0];

it('asks for an account', () => {
  render(<NotificationSettings userEmail={null} />);

  expect(screen.getByText(/belongs to an account/)).toBeInTheDocument();
  expect(getNotificationSettings).not.toHaveBeenCalled();
});

it('shows the settings and saves a change', async () => {
  await open();
  expect(screen.getByLabelText('New listings')).toBeChecked();
  expect(screen.getByLabelText('Lower prices')).not.toBeChecked();

  fireEvent.click(screen.getByLabelText('Lower prices'));
  fireEvent.change(screen.getByLabelText('Smallest price drop, %'), { target: { value: '3' } });
  fireEvent.change(screen.getByLabelText('Quiet from'), { target: { value: '22:00' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save' }));

  expect(await screen.findByRole('status')).toBeInTheDocument();
  expect(saved()).toMatchObject({
    price_alerts_enabled: true,
    price_drop_threshold: 3,
    quiet_hours_start: '22:00',
  });
  expect(saved()).not.toHaveProperty('unsubscribed_at');
});

it('turns every letter on and off with one switch', async () => {
  await open({ email_enabled: false, saved_search_enabled: false });
  expect(screen.getByLabelText('New listings')).toBeDisabled();

  fireEvent.click(screen.getByLabelText('Send me letters about my saved searches'));
  expect(screen.getByLabelText('New listings')).toBeEnabled();
  fireEvent.click(screen.getByRole('button', { name: 'Save' }));

  await waitFor(() =>
    expect(saved()).toMatchObject({ email_enabled: true, saved_search_enabled: true })
  );
});

it('asks only for the times the chosen rhythm uses', async () => {
  await open();
  expect(screen.getByLabelText('Time')).toHaveValue('08:00');
  expect(screen.queryByLabelText('Day')).not.toBeInTheDocument();

  fireEvent.change(screen.getByLabelText('How often'), { target: { value: 'weekly' } });
  expect(screen.getByLabelText('Day')).toHaveValue('monday');

  fireEvent.change(screen.getByLabelText('How often'), { target: { value: 'instant' } });
  expect(screen.queryByLabelText('Time')).not.toBeInTheDocument();
});

it.each([
  [{ sent: true }, 'status', 'on its way to anna@example.com'],
  [{ sent: false, reason: 'no_mail_server' }, 'alert', 'has no mail server'],
  [{ sent: false, reason: 'refused' }, 'alert', 'refused the letter'],
])('says what became of the test letter: %j', async (answer, role, text) => {
  (sendTestLetter as jest.Mock).mockResolvedValue(answer);
  await open();

  fireEvent.click(screen.getByRole('button', { name: 'Send a test letter' }));

  expect(await screen.findByRole(role)).toHaveTextContent(text);
});

it('offers to load again', async () => {
  (getNotificationSettings as jest.Mock).mockRejectedValueOnce(new Error('down'));
  render(<NotificationSettings userEmail="anna@example.com" />);

  fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));

  expect(await screen.findByLabelText('New listings')).toBeInTheDocument();
});
