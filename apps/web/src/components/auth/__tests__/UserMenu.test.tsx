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

const mockPath = { current: '/en' };
jest.mock('next/navigation', () => ({ usePathname: () => mockPath.current }));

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

beforeEach(() => {
  mockPath.current = '/en';
});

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
  const signedIn = (role: string) => {
    mockCapabilities.mockReturnValue(capabilities(true));
    mockAuth.mockReturnValue({
      user: { email: 'anna@example.com', role },
      isLoading: false,
      isAuthenticated: true,
      isDemoMode: false,
      logout: jest.fn(),
    } as unknown as ReturnType<typeof useAuth>);
    render(<UserMenu />);
    fireEvent.click(screen.getByRole('button', { name: /User menu/ }));
  };
  const lines = () =>
    screen.getAllByRole('menuitem').map((item) => [item.textContent, item.getAttribute('href')]);

  const AGENT = [
    ['Today', '/en/workspace/today'],
    ['Clients', '/en/workspace/clients'],
    ['My listings', '/en/workspace'],
    ['Valuations', '/en/workspace/valuations'],
    ['Leads', '/en/leads'],
    ['Documents', '/en/documents'],
    ['Agent analytics', '/en/agent-analytics'],
    ['Agency', '/en/workspace/agency'],
    ['Favorites', '/en/favorites'],
    ['Saved searches', '/en/saved-searches'],
    ['Settings', '/en/settings'],
    ['Sign Out', null],
  ];

  it.each(['agent', 'admin'])('takes an account with the role %s to every page of it', (role) => {
    signedIn(role);

    expect(lines()).toEqual(AGENT);
    expect(screen.getByRole('group', { name: 'Workspace' })).toBeInTheDocument();
  });

  it('offers a workspace to somebody who has none, and no page that refuses them', () => {
    signedIn('user');

    expect(lines()).toEqual([
      ['Workspace', '/en/workspace'],
      ['Documents', '/en/documents'],
      ['Favorites', '/en/favorites'],
      ['Saved searches', '/en/saved-searches'],
      ['Settings', '/en/settings'],
      ['Sign Out', null],
    ]);
  });

  it.each([
    ['/en/workspace', 'My listings'],
    ['/en/workspace/shortlists/42', 'My listings'],
    ['/en/workspace/agency', 'Agency'],
    ['/en/leads', 'Leads'],
  ])('says where the visitor is: %s', (path, name) => {
    mockPath.current = path;
    signedIn('agent');

    const here = screen.getAllByRole('menuitem').filter((item) => item.getAttribute('aria-current') === 'page');
    expect(here.map((item) => item.textContent)).toEqual([name]);
  });

  it('is walked with the arrows, round and round, and closed with Escape', () => {
    signedIn('agent');

    const items = screen.getAllByRole('menuitem');
    for (const item of items) {
      expect(item).toHaveFocus();
      fireEvent.keyDown(item, { key: 'ArrowDown' });
    }
    expect(items[0]).toHaveFocus();
    fireEvent.keyDown(items[0], { key: 'ArrowUp' });
    expect(items.at(-1)).toHaveFocus();

    fireEvent.keyDown(items[0], { key: 'Escape' });
    expect(screen.queryByRole('menu')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /User menu/ })).toHaveFocus();
  });
});
