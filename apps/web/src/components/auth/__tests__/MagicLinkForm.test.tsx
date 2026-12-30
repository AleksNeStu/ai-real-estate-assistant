import { act, render, screen, fireEvent, waitFor } from '@testing-library/react';

import { MagicLinkForm } from '../MagicLinkForm';
import { getCapabilities } from '@/lib/api';
import { requestMagicLink } from '@/lib/auth';

jest.mock('@/lib/api', () => ({ getCapabilities: jest.fn() }));
jest.mock('@/lib/auth', () => ({ requestMagicLink: jest.fn() }));

const withMagicLink = (magic_link: boolean) => ({
  auth: { jwt_enabled: true, oauth: { google: false, apple: false }, magic_link },
});

describe('MagicLinkForm', () => {
  beforeEach(() => jest.clearAllMocks());

  it('renders nothing when the deployment cannot send the link', async () => {
    (getCapabilities as jest.Mock).mockResolvedValue(withMagicLink(false));
    const { container } = render(<MagicLinkForm />);
    await waitFor(() => expect(getCapabilities).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
  });

  it('opens, sends the address and says to check the inbox', async () => {
    (getCapabilities as jest.Mock).mockResolvedValue(withMagicLink(true));
    (requestMagicLink as jest.Mock).mockResolvedValue({ message: 'ok' });

    render(<MagicLinkForm />);
    fireEvent.click(await screen.findByRole('button', { name: /sign-in link/i }));

    fireEvent.change(screen.getByLabelText(/e-mail for the link/i), {
      target: { value: 'buyer@example.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: /send the link/i }));

    await waitFor(() => expect(requestMagicLink).toHaveBeenCalledWith('buyer@example.com', undefined));
    expect(await screen.findByText(/expires in 15 minutes/i)).toBeInTheDocument();
  });

  it('sends the letter again after a pause', async () => {
    jest.useFakeTimers();
    try {
      (getCapabilities as jest.Mock).mockResolvedValue(withMagicLink(true));
      (requestMagicLink as jest.Mock).mockResolvedValue({ message: 'ok' });
      render(<MagicLinkForm />);
      fireEvent.click(await screen.findByRole('button', { name: /sign-in link/i }));
      fireEvent.change(screen.getByLabelText(/e-mail for the link/i), {
        target: { value: 'buyer@example.com' },
      });
      fireEvent.click(screen.getByRole('button', { name: /send the link/i }));

      expect(await screen.findByRole('button', { name: /again in 60 s/i })).toBeDisabled();
      for (let second = 0; second < 60; second++) act(() => jest.advanceTimersByTime(1000));
      fireEvent.click(screen.getByRole('button', { name: /send it again$/i }));
      await waitFor(() => expect(requestMagicLink).toHaveBeenCalledTimes(2));
      expect((requestMagicLink as jest.Mock).mock.calls[1][0]).toBe('buyer@example.com');
    } finally {
      jest.useRealTimers();
    }
  });

  it('reports a failed send', async () => {
    (getCapabilities as jest.Mock).mockResolvedValue(withMagicLink(true));
    (requestMagicLink as jest.Mock).mockRejectedValue(new Error('500'));

    render(<MagicLinkForm />);
    fireEvent.click(await screen.findByRole('button', { name: /sign-in link/i }));
    fireEvent.change(screen.getByLabelText(/e-mail for the link/i), {
      target: { value: 'a@example.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: /send the link/i }));

    expect(await screen.findByText(/could not be sent/i)).toBeInTheDocument();
  });
});
