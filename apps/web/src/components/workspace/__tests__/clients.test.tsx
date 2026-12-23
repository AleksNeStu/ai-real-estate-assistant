import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { useCapabilities } from '@/hooks/useCapabilities';
import * as api from '@/lib/api';
import { checkA11y } from '@/lib/axe-helper';
import { dayAhead, localDay } from '@/lib/day';
import type { Client, ClientSummary, Today } from '@/lib/types';

import { ClientView } from '../client-view';
import { ClientsView } from '../clients-view';
import { TodayView } from '../today-view';

const mockPush = jest.fn();
let mockUser = { role: 'agent', full_name: 'Anna Agentka' };
jest.mock('next/navigation', () => ({
  ...jest.requireActual('next/navigation'),
  useRouter: () => ({ push: mockPush }),
}));
jest.mock('@/contexts/AuthContext', () => ({ useAuth: () => ({ user: mockUser }) }));
jest.mock('@/hooks/useCapabilities', () => ({ useCapabilities: jest.fn() }));
jest.mock('@/i18n/navigation', () => ({
  Link: ({ children, ...rest }: React.ComponentProps<'a'>) => <a {...rest}>{children}</a>,
}));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  addClientNote: jest.fn(),
  answerClient: jest.fn(),
  createClient: jest.fn(),
  deleteClient: jest.fn(),
  deleteClientNote: jest.fn(),
  getAgency: jest.fn(),
  getClient: jest.fn(),
  getProperty: jest.fn(),
  getToday: jest.fn(),
  listClients: jest.fn(),
  planNextStep: jest.fn(),
  updateAppointment: jest.fn(),
  updateClient: jest.fn(),
}));
const mocked = api as jest.Mocked<typeof api>;

const TOMORROW = dayAhead(1);
const jan: ClientSummary = {
  id: 'c1',
  name: 'Jan Nowak',
  email: 'jan@example.com',
  phone: '+48 600 100 200',
  status: 'open',
  next_step: null,
  next_on: localDay(),
};
const ewa: ClientSummary = { ...jan, id: 'c2', name: 'Ewa', next_step: 'Call about the loan' };
const enquiry = {
  id: 'e1',
  name: 'Jan',
  message: 'Is the flat still free?',
  property_id: 'flat 1',
  status: 'new',
  created_at: '2026-12-20T10:00:00Z',
};
const viewing = {
  id: 'v1',
  property_id: 'flat 2',
  status: 'requested',
  proposed_datetime: '2026-12-28T14:30:00Z',
  notes: 'After work, please',
};
const today: Today = {
  day: '2026-12-23',
  open_clients: 2,
  next_on: '2026-12-24',
  items: [
    {
      client: jan,
      reasons: [
        { kind: 'enquiry', enquiry },
        { kind: 'viewing_request', viewing },
      ],
    },
    { client: ewa, reasons: [{ kind: 'step', days_late: 3 }] },
  ],
};
const card: Client = {
  ...jan,
  notes: [
    { id: 'n1', kind: 'answer', text: 'It is free', created_at: '2026-12-21T10:00:00Z' },
    { id: 'n2', kind: 'note', text: 'Has a dog', created_at: '2026-12-20T10:00:00Z' },
  ],
  enquiries: [enquiry, { ...enquiry, id: 'e0', message: 'An old one', status: 'responded' }],
  viewings: [viewing, { ...viewing, id: 'v0', status: 'completed', notes: null }],
};

beforeEach(() => {
  jest.resetAllMocks();
  mockUser = { role: 'agent', full_name: 'Anna Agentka' };
  (useCapabilities as jest.Mock).mockReturnValue({ capabilities: { email: { enabled: false } } });
  mocked.getAgency.mockResolvedValue({ my_role: 'agent' } as never);
  mocked.getToday.mockResolvedValue(today);
  mocked.getClient.mockResolvedValue(card);
  mocked.listClients.mockResolvedValue({ items: [jan, ewa], total: 3 });
  mocked.getProperty.mockRejectedValue(new api.ApiError('gone', 404));
});

const button = (name: string | RegExp) => screen.getByRole('button', { name });
// A section has the name of its control now and then.
const CONTROL = { selector: 'input, select, textarea' };
const field = (name: string) => screen.getByLabelText<HTMLInputElement>(name, CONTROL);
const type = (name: string, value: string) => fireEvent.change(field(name), { target: { value } });
const save = (name: string) => fireEvent.submit(button(name).closest('form') as HTMLFormElement);

describe('Today', () => {
  it('has each client once, with why they are here', async () => {
    const { container } = render(<TodayView />);

    const [first, second] = await screen.findAllByTestId('today-client');
    expect(first).toHaveTextContent('Waits for an answer since');
    expect(first).toHaveTextContent('Is the flat still free?');
    expect(first).toHaveTextContent('Asks for a viewing');
    expect(second).toHaveTextContent('3 days late');
    expect(second).toHaveTextContent('Call about the loan');
    expect(screen.getByText('2 clients need you')).toBeInTheDocument();
    expect(within(first).getByText('+48 600 100 200')).toHaveAttribute('href', 'tel:+48600100200');
    await checkA11y(container);
  });

  it('answers with a draft the agent changes, and saves what happens next', async () => {
    mocked.getProperty.mockResolvedValue({ title: 'Bright flat', price: 500_000 } as never);
    render(<TodayView />);
    fireEvent.click(await screen.findByRole('button', { name: 'Answer: Jan Nowak' }));

    await waitFor(() => expect(field('Your answer').value).toContain('“Bright flat”'));
    expect(field('Your answer').value).toMatch(/^Hello Jan Nowak,[^]*Anna Agentka$/);
    type('Your answer', 'Yes, it is.');
    expect(screen.getByText('Open in my mail')).toHaveAttribute(
      'href',
      'mailto:jan@example.com?subject=Your%20message&body=Yes%2C%20it%20is.'
    );
    type('Next step', ' Show the flat ');
    save('Answered, save the next step');

    await waitFor(() => expect(mocked.getToday).toHaveBeenCalledTimes(2));
    expect(mocked.answerClient).toHaveBeenCalledWith('c1', {
      status: 'open',
      next_step: 'Show the flat',
      next_on: TOMORROW,
      text: 'Yes, it is.',
    });
    expect(screen.queryByLabelText('Your answer')).not.toBeInTheDocument();
  });

  it('asks for the step and its day while the client is open, and for neither after', async () => {
    render(<TodayView />);
    fireEvent.click(await screen.findByRole('button', { name: /^Done, plan.*Ewa$/ }));

    expect(field('Next step')).toBeRequired();
    expect(field('On')).toBeRequired();
    expect(field('On')).toHaveAttribute('min', localDay());
    type('Status', 'lost');
    expect(screen.queryByLabelText('Next step', CONTROL)).not.toBeInTheDocument();
    save('Save');

    await waitFor(() => expect(mocked.planNextStep).toHaveBeenCalledWith('c2', { status: 'lost' }));
  });

  it('keeps the form open when the answer was not saved', async () => {
    mocked.answerClient.mockRejectedValue(new api.ApiError('x', 0));
    render(<TodayView />);
    fireEvent.click(await screen.findByRole('button', { name: 'Answer: Jan Nowak' }));
    type('Your answer', 'Mine');
    type('Next step', 'Call');
    save('Answered, save the next step');

    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(field('Your answer').value).toBe('Mine');
  });

  it('confirms and declines a viewing, and says who tells the visitor', async () => {
    render(<TodayView />);
    fireEvent.click(await screen.findByRole('button', { name: /^Confirm/ }));

    await waitFor(() =>
      expect(mocked.updateAppointment).toHaveBeenCalledWith('v1', { status: 'confirmed' })
    );
    expect(screen.getByText(/Write to the visitor yourself/)).toBeInTheDocument();
    expect(mocked.getToday).toHaveBeenCalledTimes(2);

    mocked.updateAppointment.mockRejectedValue(new api.ApiError('x', 0));
    fireEvent.click(button(/^Decline/));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });

  it('says when nobody waits, and until when', async () => {
    mocked.getToday.mockResolvedValue({ ...today, items: [] });
    render(<TodayView />);

    expect(await screen.findByText('Nothing waits for you today')).toBeInTheDocument();
    expect(screen.getByText(/Thursday, December 24, 2026/)).toBeInTheDocument();
  });

  it('is read again when the agent comes back to it', async () => {
    render(<TodayView />);
    await screen.findAllByTestId('today-client');
    mocked.getToday.mockResolvedValue({ ...today, items: [], next_on: null });
    fireEvent(window, new Event('focus'));

    expect(await screen.findByText(/Add a client and say/)).toBeInTheDocument();
  });

  it('offers a viewer nothing to do', async () => {
    mocked.getAgency.mockResolvedValue({ my_role: 'viewer' } as never);
    render(<TodayView />);

    await screen.findAllByTestId('today-client');
    await waitFor(() => expect(screen.queryByRole('button')).not.toBeInTheDocument());
  });

  it('says when it could not be read', async () => {
    mocked.getToday.mockRejectedValue(new api.ApiError('x', 0));
    render(<TodayView />);

    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });
});

describe('Clients', () => {
  it('shows the next step of each, finds, and brings more', async () => {
    const { container } = render(<ClientsView />);

    const [first, second] = await screen.findAllByTestId('client');
    expect(first).toHaveTextContent('Nothing is decided yet');
    expect(second).toHaveTextContent('Call about the loan');
    await checkA11y(container);
    fireEvent.click(button('Show 1 more'));
    await waitFor(() => expect(mocked.listClients).toHaveBeenLastCalledWith('', '', 2));

    type('Name, e-mail or phone', ' jan ');
    type('Status', 'won');
    mocked.listClients.mockResolvedValue({ items: [], total: 0 });
    fireEvent.submit(screen.getByRole('search'));
    await waitFor(() => expect(mocked.listClients).toHaveBeenLastCalledWith('jan', 'won', 0));
    expect(await screen.findByText('Nobody was found')).toBeInTheDocument();
  });

  it('adds the first one, with a next step', async () => {
    mocked.listClients.mockResolvedValue({ items: [], total: 0 });
    mocked.createClient.mockResolvedValue({ ...card, id: 'new' });
    render(<ClientsView />);
    fireEvent.click(await screen.findByRole('button', { name: 'Add a client' }));
    type('Name', ' Ola ');
    type('Next step', 'Send a shortlist');
    type('Note', 'Two rooms');
    save('Save');

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith('/en/workspace/clients/new'));
    expect(mocked.createClient).toHaveBeenCalledWith({
      name: 'Ola',
      email: null,
      phone: null,
      status: 'open',
      next_step: 'Send a shortlist',
      next_on: TOMORROW,
      note: 'Two rooms',
    });
  });

  it('gives an account without a workspace the way to one', () => {
    mockUser = { role: 'user', full_name: 'Carl' };
    render(<ClientsView />);

    expect(mocked.listClients).not.toHaveBeenCalled();
    expect(screen.getByRole('button')).toBeInTheDocument();
  });
});

describe('The card', () => {
  it('has what happens next, what was asked and what was noted', async () => {
    const { container } = render(<ClientView id="c1" />);

    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Jan Nowak');
    expect(screen.getByTestId('next-step')).toHaveTextContent('Nothing is decided yet');
    expect(screen.getAllByRole('button', { name: 'Answer' })).toHaveLength(1);
    expect(screen.getByText('Took place')).toBeInTheDocument();
    const [answer, note] = screen.getAllByTestId('note');
    expect(answer).toHaveTextContent('Your answer');
    expect(note).toHaveTextContent('Has a dog');
    await checkA11y(container);
  });

  it('takes a note and gives it back', async () => {
    render(<ClientView id="c1" />);
    await screen.findAllByTestId('note');
    save('Add the note');
    expect(mocked.addClientNote).not.toHaveBeenCalled();

    type('Note', ' Two rooms ');
    save('Add the note');
    await waitFor(() => expect(mocked.addClientNote).toHaveBeenCalledWith('c1', 'Two rooms'));
    await waitFor(() => expect(field('Note').value).toBe(''));

    fireEvent.click(screen.getAllByRole('button', { name: /^Delete: / })[1]);
    await waitFor(() => expect(mocked.deleteClientNote).toHaveBeenCalledWith('c1', 'n2'));
  });

  it('is corrected', async () => {
    render(<ClientView id="c1" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Edit' }));
    expect(screen.queryByLabelText('Next step', CONTROL)).not.toBeInTheDocument();
    type('Phone', '');
    save('Save');

    await waitFor(() =>
      expect(mocked.updateClient).toHaveBeenCalledWith('c1', {
        name: 'Jan Nowak',
        email: 'jan@example.com',
        phone: null,
      })
    );
  });

  it('is deleted only after a question', async () => {
    render(<ClientView id="c1" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Delete the client' }));
    expect(mocked.deleteClient).not.toHaveBeenCalled();
    fireEvent.click(
      within(screen.getByRole('dialog')).getByRole('button', { name: 'Delete the client' })
    );

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith('/en/workspace/clients'));
    expect(mocked.deleteClient).toHaveBeenCalledWith('c1');
  });

  it('can be opened again after it ended', async () => {
    mocked.getClient.mockResolvedValue({ ...card, status: 'won', next_on: null });
    render(<ClientView id="c1" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Go on with them' }));

    expect(screen.getByTestId('next-step')).toHaveTextContent('Closed: it worked out');
    expect(field('Next step')).toBeRequired();
  });

  it('says when it is not there', async () => {
    mocked.getClient.mockRejectedValue(new api.ApiError('x', 404));
    render(<ClientView id="c1" />);

    expect(await screen.findByRole('alert')).toHaveTextContent('Nothing was found');
  });

  it('is only read by a viewer', async () => {
    mocked.getAgency.mockResolvedValue({ my_role: 'viewer' } as never);
    render(<ClientView id="c1" />);

    await screen.findAllByTestId('note');
    await waitFor(() => expect(screen.queryByRole('button')).not.toBeInTheDocument());
  });
});
