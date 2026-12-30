import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import RegisterPage from '../register/page';
import { register } from '@/lib/auth';

// Mock next-intl is handled globally via __mocks__/next-intl.tsx
// The mock useTranslations returns the key itself, e.g. t('register.fullNameLabel') => 'register.fullNameLabel'

// Shared mock push reference so the module-level next/navigation mock uses it
const mockPush = jest.fn();
const mockAddress = { search: '' };

// Override next/navigation mock for this test file
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: mockPush, replace: jest.fn(), prefetch: jest.fn() }),
  useSearchParams: () => new URLSearchParams(mockAddress.search),
  usePathname: () => '/',
  useParams: () => ({}),
}));

// Mock hooks and modules used by the register page
jest.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    refreshUser: jest.fn().mockResolvedValue(undefined),
  }),
}));
jest.mock('@/lib/auth', () => ({
  register: jest.fn().mockResolvedValue(undefined),
}));
jest.mock('@/components/auth/OAuthButtons', () => ({
  OAuthButtons: ({ isLoading }: { isLoading: boolean }) => (
    <div data-testid="oauth-buttons">OAuth {isLoading ? 'loading' : 'ready'}</div>
  ),
}));

describe('RegisterPage', () => {
  beforeEach(() => {
    jest.useFakeTimers();
    jest.clearAllMocks();
    mockAddress.search = '';
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it('renders registration form correctly', () => {
    render(<RegisterPage />);
    // The mock resolves the real `en` catalogue, so the form shows the copy a reader sees
    expect(screen.getByText('Create an account')).toBeInTheDocument();
    expect(screen.getByLabelText('Full Name')).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
    expect(screen.getByLabelText('Password')).toBeInTheDocument();
    // Submit button text is t('register.submit')
    expect(screen.getByRole('button', { name: /create account/i })).toBeInTheDocument();
  });

  it('does not create an account without the consent', async () => {
    render(<RegisterPage />);

    // The consent box is required in the markup, so the browser refuses the
    // submission on its own - the account is never created.
    const consentInput = screen.getByRole('checkbox', { name: /I agree/ });
    expect(consentInput).toBeRequired();

    fireEvent.change(screen.getByLabelText('Email'), {
      target: { value: 'test@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'password123' },
    });
    fireEvent.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => {
      expect(register).not.toHaveBeenCalled();
    });
    expect(mockPush).not.toHaveBeenCalled();
  });

  it('submits form with correct values', async () => {
    render(<RegisterPage />);

    const nameInput = screen.getByLabelText('Full Name');
    const emailInput = screen.getByLabelText('Email');
    const passwordInput = screen.getByLabelText('Password');
    const consentInput = screen.getByRole('checkbox', { name: /I agree/ });
    const submitButton = screen.getByRole('button', { name: /create account/i });

    fireEvent.change(nameInput, { target: { value: 'John Doe' } });
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });
    fireEvent.change(passwordInput, { target: { value: 'password123' } });
    // The consent travels with the request: the backend writes the
    // `gdpr_consent_at` stamp from it.
    fireEvent.click(consentInput);

    fireEvent.click(submitButton);

    // Check loading state
    expect(submitButton).toBeDisabled();
    expect(document.querySelector('.animate-spin')).toBeTruthy();

    // Fast-forward time wrapped in act
    act(() => {
      jest.runAllTimers();
    });

    // Wait for mock API call
    await waitFor(() => {
      expect(mockPush).toHaveBeenCalledWith('/');
    });
    expect(register).toHaveBeenCalledWith(
      'test@example.com',
      'password123',
      'John Doe',
      true,
      'user',
      undefined
    );
  });

  it.each([
    ['?redirect=/en/favorites', '/en/favorites'],
    ['?redirect=https://evil.example', '/'],
  ])('goes back to the page the visitor came for: %s', async (search, target) => {
    mockAddress.search = search;
    render(<RegisterPage />);
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'anna@example.com' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'password123' } });
    fireEvent.click(screen.getByRole('checkbox', { name: /I agree/ }));
    fireEvent.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith(target));
  });

  it('keeps the page for somebody who has an account', () => {
    mockAddress.search = '?redirect=/en/favorites';
    render(<RegisterPage />);

    expect(screen.getByTestId('auth-login-link')).toHaveAttribute(
      'href',
      '/en/auth/login?redirect=%2Fen%2Ffavorites'
    );
  });

  it('takes an agent to their desk', async () => {
    render(<RegisterPage />);
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'anna@example.com' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'password123' } });
    fireEvent.click(screen.getByRole('checkbox', { name: /I am an estate agent/ }));
    fireEvent.click(screen.getByRole('checkbox', { name: /I agree/ }));
    fireEvent.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith('/en/workspace'));
    expect(register).toHaveBeenCalledWith('anna@example.com', 'password123', '', true, 'agent', undefined);
  });
});
