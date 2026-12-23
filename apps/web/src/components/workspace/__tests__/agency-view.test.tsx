import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { useAuth } from '@/contexts/AuthContext';
import {
  ApiError,
  changeAgencyRole,
  closeAgency,
  getAgency,
  handListingsOver,
  inviteToAgency,
  listColleagueProperties,
  openAgency,
  removeAgencyMember,
  takeInvitationBack,
} from '@/lib/api';
import { checkA11y } from '@/lib/axe-helper';
import type { Agency, AgencyMember, AgencyRole } from '@/lib/types';

import { AgencyView } from '../agency-view';

/** The page of an agency, as an owner, a colleague and somebody outside it see it. */

jest.mock('@/contexts/AuthContext', () => ({ useAuth: jest.fn() }));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  changeAgencyRole: jest.fn(),
  closeAgency: jest.fn(),
  getAgency: jest.fn(),
  handListingsOver: jest.fn(),
  inviteToAgency: jest.fn(),
  listColleagueProperties: jest.fn(),
  openAgency: jest.fn(),
  removeAgencyMember: jest.fn(),
  takeInvitationBack: jest.fn(),
}));

const olga: AgencyMember = {
  id: 'm1',
  name: 'Olga',
  email: 'olga@example.com',
  role: 'owner',
  me: true,
};
const anna: AgencyMember = {
  id: 'm2',
  name: 'Anna',
  email: 'anna@example.com',
  role: 'agent',
  me: false,
};
const alone: Agency = {
  agency: null,
  my_role: null,
  may_open: false,
  members: [],
  invitations: [],
};

/** The agency as the person with this role sees it: only an owner sees addresses. */
const seenBy = (role: AgencyRole): Agency => ({
  agency: { name: 'Dom i Klucz' },
  my_role: role,
  may_open: false,
  members:
    role === 'owner'
      ? [olga, anna]
      : [
          { ...olga, me: false, email: null },
          { ...anna, me: true, role, email: null },
        ],
  invitations:
    role === 'owner' ? [{ id: 'i1', role: 'viewer', expires_at: '2026-12-30T10:00:00Z' }] : [],
});

const refusal = (code: string) =>
  new ApiError('refused', 409, undefined, undefined, { code } as never);

beforeEach(() => {
  jest.resetAllMocks();
  jest.mocked(useAuth).mockReturnValue({ user: { role: 'agent' } } as never);
  jest.mocked(getAgency).mockResolvedValue(seenBy('owner'));
  jest.mocked(listColleagueProperties).mockResolvedValue({
    items: [
      {
        id: 'p1',
        title: 'Bright flat',
        city: 'Kraków',
        reference: 'A-1',
        agent_name: 'Anna',
        photos: [{ id: 'f1', kind: 'photo', width: 800, height: 600 }],
      },
      { id: 'p2', title: 'House', city: 'Łódź', photos: [] },
    ],
    total: 3,
    cities: ['Kraków', 'Łódź'],
  });
});

it('says how to join to somebody who works on their own', async () => {
  jest.mocked(getAgency).mockResolvedValue(alone);
  render(<AgencyView />);

  expect(await screen.findByText(/ask its owner for a link/)).toBeInTheDocument();
  expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  expect(listColleagueProperties).not.toHaveBeenCalled();
});

it('lets whoever runs the installation open the agency', async () => {
  jest.mocked(getAgency).mockResolvedValue({ ...alone, may_open: true });
  jest.mocked(openAgency).mockRejectedValueOnce(refusal('exists'));
  jest.mocked(openAgency).mockResolvedValueOnce(seenBy('owner'));
  render(<AgencyView />);

  fireEvent.change(await screen.findByLabelText('Name of the agency'), {
    target: { value: '  Dom i Klucz ' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Open the agency' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('already has an agency');

  fireEvent.click(screen.getByRole('button', { name: 'Open the agency' }));
  expect(await screen.findByRole('heading', { level: 1, name: 'Dom i Klucz' })).toBeVisible();
  expect(openAgency).toHaveBeenLastCalledWith('Dom i Klucz');
});

it('gives an owner the people, their roles and the way out', async () => {
  const { container } = render(<AgencyView />);

  const [me, colleague] = await screen.findAllByTestId('agency-member');
  expect(me).toHaveTextContent('Olga (you)');
  expect(within(me).queryByRole('button', { name: /Remove/ })).not.toBeInTheDocument();
  expect(colleague).toHaveTextContent('anna@example.com');

  fireEvent.change(screen.getByLabelText('Role: Anna'), { target: { value: 'viewer' } });
  await waitFor(() => expect(changeAgencyRole).toHaveBeenCalledWith('m2', 'viewer'));
  await waitFor(() => expect(getAgency).toHaveBeenCalledTimes(2));

  fireEvent.click(screen.getByRole('button', { name: 'Remove: Anna' }));
  expect(removeAgencyMember).not.toHaveBeenCalled();
  fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Remove' }));
  await waitFor(() => expect(removeAgencyMember).toHaveBeenCalledWith('m2'));
  await checkA11y(container);
});

it('says why the last owner stays one, and offers them no way out that is refused', async () => {
  jest.mocked(changeAgencyRole).mockRejectedValue(refusal('last_owner'));
  render(<AgencyView />);

  fireEvent.change(await screen.findByLabelText('Role: Olga'), { target: { value: 'agent' } });

  expect(await screen.findByRole('alert')).toHaveTextContent('The agency needs an owner');
  expect(screen.queryByRole('button', { name: 'Leave' })).not.toBeInTheDocument();
});

it('lets an owner leave when there is another one', async () => {
  jest.mocked(getAgency).mockResolvedValue({
    ...seenBy('owner'),
    members: [olga, { ...anna, role: 'owner' }],
  });
  render(<AgencyView />);

  fireEvent.click(await screen.findByRole('button', { name: 'Leave' }));
  fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Leave' }));

  await waitFor(() => expect(removeAgencyMember).toHaveBeenCalledWith('m1'));
});

it('asks before it closes the agency, and takes no for an answer', async () => {
  jest.mocked(closeAgency).mockResolvedValue(undefined);
  render(<AgencyView />);

  fireEvent.click(await screen.findByRole('button', { name: 'Close the agency' }));
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
  expect(closeAgency).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole('button', { name: 'Close the agency' }));
  jest.mocked(getAgency).mockResolvedValue(alone);
  const dialog = screen.getByRole('dialog');
  fireEvent.click(within(dialog).getByRole('button', { name: 'Close the agency' }));
  expect(await screen.findByText(/You work on your own now/)).toBeInTheDocument();
});

it('makes a link, copies it once and takes one back', async () => {
  const writeText = jest.fn().mockResolvedValue(undefined);
  Object.assign(navigator, { clipboard: { writeText } });
  jest.mocked(inviteToAgency).mockResolvedValue({
    id: 'i2',
    role: 'viewer',
    expires_at: '2026-12-30T10:00:00Z',
    token: 'the-secret',
  });
  render(<AgencyView />);

  fireEvent.change(await screen.findByLabelText('They join as'), { target: { value: 'viewer' } });
  fireEvent.click(screen.getByRole('button', { name: 'Create a link' }));
  const link = await screen.findByTestId('agency-link');
  expect(link).toHaveTextContent(/\/en\/workspace\/join\/the-secret$/);
  expect(inviteToAgency).toHaveBeenCalledWith('viewer');
  fireEvent.click(screen.getByRole('button', { name: 'Copy the link' }));
  await screen.findByRole('button', { name: 'Copied' });
  expect(writeText).toHaveBeenCalledWith(link.textContent);

  fireEvent.click(screen.getByRole('button', { name: 'Take the link back' }));
  await waitFor(() => expect(takeInvitationBack).toHaveBeenCalledWith('i1'));

  jest.mocked(inviteToAgency).mockRejectedValue(refusal('too_many'));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Create a link' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Create a link' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Too many links');
});

it.each(['agent', 'viewer'] as const)(
  'shows the %s who is in it, and no controls',
  async (role) => {
    jest.mocked(getAgency).mockResolvedValue(seenBy(role));
    render(<AgencyView />);

    expect(await screen.findAllByTestId('agency-member')).toHaveLength(2);
    expect(screen.getByRole('button', { name: 'Leave' })).toBeInTheDocument();
    const people = within(screen.getByRole('region', { name: 'People' }));
    expect(people.queryByRole('combobox')).not.toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /Remove|Close|link|Hand over/ })
    ).not.toBeInTheDocument();
  }
);

it('gives the listings of one person to another, and says what stayed', async () => {
  jest.mocked(handListingsOver).mockResolvedValue({ moved: 3, stayed: 1 });
  render(<AgencyView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Hand over the listings: Anna' }));
  const dialog = within(screen.getByRole('dialog'));
  expect(dialog.getAllByRole('option').map((option) => option.textContent)).toEqual(['Olga']);
  fireEvent.click(dialog.getByRole('button', { name: 'Hand over' }));

  expect(await dialog.findByRole('status')).toHaveTextContent('3 listings moved to Olga.');
  expect(dialog.getByRole('status')).toHaveTextContent('1 stayed: Olga has a listing');
  expect(handListingsOver).toHaveBeenCalledWith('m2', 'm1');
  expect(listColleagueProperties).toHaveBeenCalledTimes(2);
});

it('says why nothing changed hands, and when there is nobody to receive', async () => {
  jest.mocked(handListingsOver).mockRejectedValue(refusal('no_room'));
  render(<AgencyView />);
  fireEvent.click(await screen.findByRole('button', { name: 'Hand over the listings: Anna' }));
  fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Hand over' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('This colleague has no room');
  fireEvent.click(screen.getByRole('button', { name: 'Close' }));

  jest.mocked(getAgency).mockResolvedValue({
    ...seenBy('owner'),
    members: [olga, { ...anna, role: 'viewer' }],
  });
  fireEvent.change(screen.getByLabelText('Role: Anna'), { target: { value: 'viewer' } });
  await waitFor(() => expect(screen.getByLabelText('Role: Anna')).toHaveValue('viewer'));
  fireEvent.click(screen.getByRole('button', { name: 'Hand over the listings: Olga' }));
  expect(await screen.findByText(/There is nobody to receive them/)).toBeInTheDocument();
});

it('lists what the colleagues have, and whose it is', async () => {
  render(<AgencyView />);

  const [flat, house] = await screen.findAllByTestId('colleague-listing');
  expect(flat).toHaveTextContent('Anna · A-1');
  expect(house).toHaveTextContent('No name given');

  fireEvent.click(screen.getByRole('button', { name: 'Show more (1 left)' }));
  await waitFor(() => expect(listColleagueProperties).toHaveBeenLastCalledWith({}, 2));

  jest.mocked(listColleagueProperties).mockResolvedValue({
    items: [],
    total: 0,
    cities: ['Kraków'],
  });
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: ' Gdańsk ' } });
  fireEvent.submit(screen.getByRole('search'));
  expect(await screen.findByText('Nothing matches this search.')).toBeInTheDocument();
  expect(listColleagueProperties).toHaveBeenLastCalledWith({ q: 'Gdańsk', currency: 'PLN' }, 0);
});

it('says so when the colleagues have nothing, or cannot be read', async () => {
  jest.mocked(listColleagueProperties).mockRejectedValueOnce(new ApiError('down', 500));
  jest.mocked(listColleagueProperties).mockResolvedValueOnce({ items: [], total: 0, cities: [] });
  render(<AgencyView />);

  fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));

  expect(await screen.findByText('Your colleagues have no listings yet.')).toBeInTheDocument();
});

it('asks again when the agency could not be read', async () => {
  jest.mocked(getAgency).mockRejectedValueOnce(new ApiError('down', 500));
  render(<AgencyView />);

  fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));

  expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Dom i Klucz');
});

it('offers a workspace first to an account without one', () => {
  jest.mocked(useAuth).mockReturnValue({ user: { role: 'user' }, refreshUser: jest.fn() } as never);
  render(<AgencyView />);

  expect(screen.getByRole('button', { name: 'Start as an agent' })).toBeInTheDocument();
  expect(getAgency).not.toHaveBeenCalled();
});
