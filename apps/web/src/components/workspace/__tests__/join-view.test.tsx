import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { ApiError, joinAgency, seeInvitation } from '@/lib/api';
import { checkA11y } from '@/lib/axe-helper';

import { JoinView } from '../join-view';

/** What somebody sees who was sent a link to an agency. */

const push = jest.fn();
const refreshUser = jest.fn();
jest.mock('next/navigation', () => ({ useRouter: () => ({ push }) }));
jest.mock('@/contexts/AuthContext', () => ({ useAuth: () => ({ refreshUser }) }));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  joinAgency: jest.fn(),
  seeInvitation: jest.fn(),
}));

const refusal = (status: number, code: string) =>
  new ApiError('refused', status, undefined, undefined, { code } as never);

beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(seeInvitation).mockResolvedValue({ agency_name: 'Dom i Klucz', role: 'agent' });
});

it('says what the colleagues and the owner will see before it is accepted', async () => {
  const { container } = render(<JoinView token="secret" />);

  expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Join Dom i Klucz');
  expect(screen.getByText(/Your colleagues will see your listings/)).toBeInTheDocument();
  expect(screen.getByText(/owns the agency also sees your e-mail address/)).toBeInTheDocument();
  expect(joinAgency).not.toHaveBeenCalled();
  await checkA11y(container);

  fireEvent.click(screen.getByRole('button', { name: 'Join the agency' }));
  await waitFor(() => expect(push).toHaveBeenCalledWith('/en/workspace/agency'));
  expect(joinAgency).toHaveBeenCalledWith('secret');
  expect(refreshUser).toHaveBeenCalled();
});

it('tells a viewer that they will change nothing', async () => {
  jest.mocked(seeInvitation).mockResolvedValue({ agency_name: 'Dom', role: 'viewer' });
  render(<JoinView token="secret" />);

  expect(await screen.findByText(/change nothing in your workspace/)).toBeInTheDocument();
});

it('says that a used link is dead, on the way in and at the button', async () => {
  jest.mocked(joinAgency).mockRejectedValue(refusal(404, 'no_invitation'));
  render(<JoinView token="secret" />);
  fireEvent.click(await screen.findByRole('button', { name: 'Join the agency' }));

  expect(await screen.findByText('This link does not work any more')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'To my agency' })).toHaveAttribute(
    'href',
    '/en/workspace/agency'
  );
});

it('tells a member that they are in already', async () => {
  jest.mocked(joinAgency).mockRejectedValue(refusal(409, 'already_member'));
  render(<JoinView token="secret" />);
  fireEvent.click(await screen.findByRole('button', { name: 'Join the agency' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('You are in the agency already');
  expect(push).not.toHaveBeenCalled();
});

it('asks again when the link could not be read', async () => {
  jest.mocked(seeInvitation).mockRejectedValueOnce(new ApiError('down', 500));
  render(<JoinView token="secret" />);
  fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));

  expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Join Dom i Klucz');
});
