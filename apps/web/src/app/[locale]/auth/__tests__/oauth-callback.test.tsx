import { act, render, screen } from '@testing-library/react';

import { useAuth } from '@/contexts/AuthContext';
import { keepReturnPath } from '@/lib/return-path';

import OAuthCallbackPage from '../oauth/callback/page';

/** Where somebody lands who signed in at Google, or somewhere else. */

const push = jest.fn();
const mockAddress = { search: '' };
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push }),
  useSearchParams: () => new URLSearchParams(mockAddress.search),
}));
jest.mock('@/contexts/AuthContext', () => ({ useAuth: jest.fn() }));

const arrives = (role: string, search = '') => {
  mockAddress.search = search;
  jest.mocked(useAuth).mockReturnValue({ user: { role } } as never);
  render(<OAuthCallbackPage />);
  act(() => jest.runAllTimers());
};

beforeEach(() => {
  jest.useFakeTimers();
  jest.resetAllMocks();
  sessionStorage.clear();
});
afterEach(() => jest.useRealTimers());

it('goes back to the page they came for, once', () => {
  keepReturnPath('/en/workspace/join/secret');
  arrives('user');

  expect(push).toHaveBeenCalledTimes(1);
  expect(push).toHaveBeenCalledWith('/en/workspace/join/secret');
  expect(sessionStorage).toHaveLength(0);
});

it.each([
  ['agent', '/workspace'],
  ['user', '/'],
])('takes an account with the role %s to %s', (role, target) => {
  arrives(role);

  expect(push).toHaveBeenCalledWith(target);
});

it('goes back to the sign-in with a reason, and keeps the page for the next try', () => {
  keepReturnPath('/en/workspace/join/secret');
  arrives('user', '?error=access_denied');

  expect(screen.getByRole('heading')).toBeInTheDocument();
  expect(push).toHaveBeenCalledWith('/auth/login?redirect=%2Fen%2Fworkspace%2Fjoin%2Fsecret');
});
