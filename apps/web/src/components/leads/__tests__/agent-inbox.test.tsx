import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { AgentInbox } from '../agent-inbox';
import * as api from '@/lib/api';
import { useCapabilities } from '@/hooks/useCapabilities';

jest.mock('@/lib/api', () => ({
  ApiError: jest.requireActual('@/lib/api/client').ApiError,
  getOwnInquiries: jest.fn(),
  getOwnAppointments: jest.fn(),
  updateInquiry: jest.fn(),
  updateAppointment: jest.fn(),
}));
jest.mock('@/i18n/navigation', () => ({
  Link: ({ children, ...rest }: React.ComponentProps<'a'>) => <a {...rest}>{children}</a>,
}));
jest.mock('@/hooks/useCapabilities', () => ({ useCapabilities: jest.fn() }));

const mocked = api as jest.Mocked<typeof api>;
const page = <T,>(...items: T[]) => ({
  items,
  total: items.length,
  page: 1,
  page_size: 100,
  total_pages: 1,
});

const message = {
  id: 'm1',
  agent_id: 'a1',
  name: 'Vera Buyer',
  email: 'vera@example.com',
  phone: '+48 600 000 000',
  property_id: 'flat 1',
  inquiry_type: 'property' as const,
  message: 'Is the flat still free?',
  status: 'new' as const,
  created_at: '2026-12-20T10:00:00Z',
};
const viewing = {
  id: 'v1',
  agent_id: 'a1',
  client_name: 'Olaf Tenant',
  client_email: 'olaf@example.com',
  property_id: 'flat 2',
  proposed_datetime: '2026-12-28T14:30:00Z',
  duration_minutes: 60,
  status: 'requested' as const,
  created_at: '2026-12-20T10:00:00Z',
  updated_at: '2026-12-20T10:00:00Z',
};

function mail(enabled: boolean) {
  (useCapabilities as jest.Mock).mockReturnValue({ capabilities: { email: { enabled } } });
}

beforeEach(() => {
  jest.resetAllMocks();
  mail(true);
  mocked.getOwnInquiries.mockImplementation(async (params) =>
    params?.status === 'new' ? page(message) : page()
  );
  mocked.getOwnAppointments.mockResolvedValue(page(viewing));
});

const row = (name: string) => screen.getByText(name).closest('li') as HTMLElement;

it('shows who wrote, what they wrote and how to reach them', async () => {
  render(<AgentInbox />);

  await screen.findByText('Is the flat still free?');
  const vera = within(row('Vera Buyer'));
  expect(vera.getByRole('link', { name: 'Reply' })).toHaveAttribute(
    'href',
    'mailto:vera@example.com'
  );
  expect(vera.getByRole('link', { name: '+48 600 000 000' })).toHaveAttribute(
    'href',
    'tel:+48600000000'
  );
  expect(vera.getByRole('link', { name: 'Listing' })).toHaveAttribute(
    'href',
    expect.stringContaining('/property/flat%201')
  );
});

it('takes an answered message off the list', async () => {
  render(<AgentInbox />);
  await screen.findByText('Vera Buyer');

  fireEvent.click(screen.getByRole('button', { name: 'Mark as answered' }));

  await waitFor(() => expect(screen.queryByText('Vera Buyer')).not.toBeInTheDocument());
  expect(mocked.updateInquiry).toHaveBeenCalledWith('m1', { status: 'responded' });
  expect(screen.getByText('Olaf Tenant')).toBeInTheDocument();
});

it.each([
  ['Confirm', 'confirmed'],
  ['Decline', 'cancelled'],
])('%s answers the viewing request', async (label, status) => {
  render(<AgentInbox />);
  await screen.findByText('Olaf Tenant');

  fireEvent.click(screen.getByRole('button', { name: label }));

  await waitFor(() => expect(screen.queryByText('Olaf Tenant')).not.toBeInTheDocument());
  expect(mocked.updateAppointment).toHaveBeenCalledWith('v1', { status });
});

it('keeps the request when the answer did not go through', async () => {
  mocked.updateAppointment.mockRejectedValue(new Error('down'));
  render(<AgentInbox />);
  await screen.findByText('Olaf Tenant');

  fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('was not saved');
  expect(screen.getByText('Olaf Tenant')).toBeInTheDocument();
});

it('says who tells the visitor', async () => {
  const { unmount } = render(<AgentInbox />);
  expect(await screen.findByText(/The visitor gets your answer by e-mail/)).toBeInTheDocument();
  unmount();

  mail(false);
  render(<AgentInbox />);
  expect(await screen.findByText(/cannot send e-mail/)).toBeInTheDocument();
});

it('is not drawn for an account without an agent profile', async () => {
  mocked.getOwnInquiries.mockRejectedValue(new api.ApiError('Agent profile not found', 404));

  const { container } = render(<AgentInbox />);

  await waitFor(() => expect(mocked.getOwnInquiries).toHaveBeenCalled());
  expect(container).toBeEmptyDOMElement();
});

it('offers to try again when the inbox could not be read', async () => {
  mocked.getOwnAppointments.mockRejectedValueOnce(new api.ApiError('down', 500));
  render(<AgentInbox />);

  fireEvent.click(await screen.findByRole('button', { name: 'Try again' }));

  expect(await screen.findByText('Vera Buyer')).toBeInTheDocument();
});

it('shows the requests to somebody who only looks on, without an answer to give', async () => {
  render(<AgentInbox looksOn />);

  expect(await screen.findByText('Is the flat still free?')).toBeInTheDocument();
  expect(screen.getByText('Olaf Tenant')).toBeInTheDocument();
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});
