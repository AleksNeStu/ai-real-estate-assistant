import { fireEvent, render, screen } from '@testing-library/react';

import { UserMenu } from '@/components/auth/UserMenu';
import { useAuth } from '@/contexts/AuthContext';
import { useCapabilities } from '@/hooks/useCapabilities';

/**
 * A deployment without accounts cannot honour Sign in or Sign up, so the top
 * bar offers neither. While the capabilities are still loading the buttons
 * render as before, so the bar does not jump when the answer arrives.
 */

jest.mock('@/contexts/AuthContext', () => ({
  useAuth: jest.fn(),
}));

jest.mock('@/hooks/useCapabilities', () => ({
  useCapabilities: jest.fn(),
}));

const mockAuth = useAuth as jest.MockedFunction<typeof useAuth>;
const mockCapabilities = useCapabilities as jest.MockedFunction<typeof useCapabilities>;

function capabilities(jwtEnabled: boolean) {
  return {
    capabilities: {
      auth: { jwt_enabled: jwtEnabled, demo_user_bypass: false, oauth: { google: false, apple: false } },
    },
    loading: false,
  } as unknown as ReturnType<typeof useCapabilities>;
}

describe('UserMenu for an anonymous visitor', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockAuth.mockReturnValue({
      user: null,
      isLoading: false,
      isAuthenticated: false,
      isDemoMode: false,
      logout: jest.fn(),
    } as unknown as ReturnType<typeof useAuth>);
  });

  it('shows Sign in and Sign up when the deployment has accounts', () => {
    mockCapabilities.mockReturnValue(capabilities(true));
    render(<UserMenu />);

    expect(screen.getByRole('link', { name: 'Sign In' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Sign Up' })).toBeInTheDocument();
  });

  it('shows neither when the deployment runs without accounts', () => {
    mockCapabilities.mockReturnValue(capabilities(false));
    const { container } = render(<UserMenu />);

    expect(screen.queryByRole('link', { name: 'Sign In' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Sign Up' })).not.toBeInTheDocument();
    expect(container).toBeEmptyDOMElement();
  });

  it('keeps the buttons while the capabilities are loading', () => {
    mockCapabilities.mockReturnValue({ capabilities: null, loading: true } as unknown as ReturnType<
      typeof useCapabilities
    >);
    render(<UserMenu />);

    expect(screen.getByRole('link', { name: 'Sign In' })).toBeInTheDocument();
  });
});

describe('UserMenu for an account', () => {
  it('leads to the workspace, and the arrows walk every line', () => {
    mockCapabilities.mockReturnValue(capabilities(true));
    mockAuth.mockReturnValue({
      user: { email: 'anna@example.com', role: 'user' },
      isLoading: false,
      isAuthenticated: true,
      isDemoMode: false,
      logout: jest.fn(),
    } as unknown as ReturnType<typeof useAuth>);
    render(<UserMenu />);
    fireEvent.click(screen.getByRole('button', { name: /User menu/ }));

    const items = screen.getAllByRole('menuitem');
    expect(items.map((item) => item.textContent)).toEqual([
      'Workspace',
      'Profile',
      'Settings',
      'Sign Out',
    ]);
    expect(items[0]).toHaveAttribute('href', '/en/workspace');
    for (const item of items) {
      expect(item).toHaveFocus();
      fireEvent.keyDown(item, { key: 'ArrowDown' });
    }
    expect(items[0]).toHaveFocus();
  });
});
