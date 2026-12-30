import { fireEvent, render, screen } from '@testing-library/react';

import MagicLinkPage from '../magic-link/page';
import { ApiError } from '@/lib/api';
import { signInWithLink } from '@/lib/auth';

jest.mock('@/lib/auth', () => ({ signInWithLink: jest.fn() }));
const mockAddress = { search: '' };
jest.mock('next/navigation', () => ({
  ...jest.requireActual('next/navigation'),
  useSearchParams: () => new URLSearchParams(mockAddress.search),
}));

const open = (query: string) => {
  mockAddress.search = query;
  render(<MagicLinkPage />);
};

describe('the page of a sign-in link', () => {
  beforeEach(() => jest.clearAllMocks());

  it('does nothing when it is opened: a mail scanner opens it too', () => {
    open('token=abc');
    expect(screen.getByRole('button', { name: /sign in/i })).toBeEnabled();
    expect(signInWithLink).not.toHaveBeenCalled();
  });

  it('says that a used link is over and leads to a new one', async () => {
    (signInWithLink as jest.Mock).mockRejectedValue(new ApiError('link_invalid', 400));
    open('token=abc');
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/expired or was already used/i)).toBeInTheDocument();
    expect(signInWithLink).toHaveBeenCalledWith('abc');
    expect(screen.getByRole('link', { name: /new link/i })).toHaveAttribute(
      'href',
      expect.stringContaining('/auth/login')
    );
  });

  it('keeps the button when the server did not answer', async () => {
    (signInWithLink as jest.Mock).mockRejectedValue(new Error('network'));
    open('token=abc');
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/try again/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in/i })).toBeEnabled();
  });
});
