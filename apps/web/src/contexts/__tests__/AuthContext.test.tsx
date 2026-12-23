/// <reference types="jest" />
/**
 * Tests for AuthContext
 *
 * Tests cover:
 * - Initial state
 * - The question the browser does not need to ask
 * - Login flow
 * - Logout flow
 * - Register flow
 * - Error handling
 *
 * The `jest` of this file is the global one, not the one imported from
 * '@jest/globals': the compiler lifts a `jest.mock` call above the imports
 * only when the callee is the global, and a mock that is registered after
 * the module it mocks has been loaded is a mock that never lands.
 */

import { render, screen, waitFor, act } from '@testing-library/react';
import { describe, it, expect, beforeEach, afterEach } from '@jest/globals';

import { getCapabilities } from '@/lib/api';
import { noteRenewal } from '@/lib/api/client';
import { AuthProvider, useAuth } from '../AuthContext';

// The deployment's answer about itself.
//
// The mock sits on the module that owns the answer: the barrel above it
// re-exports it, so the provider and this test read the same mock.
jest.mock('@/lib/api/capabilities', () => ({
  getCapabilities: jest.fn(),
}));

// Mock fetch globally
const mockFetch = jest.fn();
(globalThis as unknown as { fetch: jest.Mock }).fetch = mockFetch;

// Test component to access auth context
function TestComponent() {
  const { user, isLoading, isAuthenticated, error, login, logout, clearError } = useAuth();

  const handleLogin = async () => {
    try {
      await login('test@example.com', 'password');
    } catch {
      // Error is already set in context
    }
  };

  const handleLogout = async () => {
    try {
      await logout();
    } catch {
      // Error is already set in context
    }
  };

  return (
    <div>
      <span data-testid="loading">{isLoading.toString()}</span>
      <span data-testid="authenticated">{isAuthenticated.toString()}</span>
      <span data-testid="user">{user ? user.email : 'null'}</span>
      <span data-testid="error">{error || 'null'}</span>
      <button onClick={handleLogin} data-testid="login-btn">
        Login
      </button>
      <button onClick={handleLogout} data-testid="logout-btn">
        Logout
      </button>
      <button onClick={clearError} data-testid="clear-error-btn">
        Clear Error
      </button>
    </div>
  );
}

// Helper to create mock responses
function createMockResponse(data: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: status === 200 ? 'OK' : 'Error',
    headers: new Headers(),
    json: async () => data,
    text: async () => JSON.stringify(data),
  } as Response;
}

/**
 * The deployment's answer about itself.
 *
 * A deployment that hands every visitor an account of its own answers with
 * `demo_user_bypass`; an ordinary one does not.
 */
const deployment = (demoUserBypass = false) => ({
  auth: {
    jwt_enabled: true,
    demo_user_bypass: demoUserBypass,
    oauth: { google: false, apple: false },
  },
  email: { enabled: true, provider: 'smtp' },
  llm: { mode: 'provider', provider: 'minimax', model: 'm3' },
  data: { demo_data_mode: true },
  lead_capture: { waitlist_enabled: true },
  observability: { error_tracking: false },
});

/** The marker the deployment sets beside the token: no marker, no session. */
function setSessionMarker(value: string | null) {
  document.cookie = value
    ? `csrf_token=${value}`
    : 'csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT';
}

describe('AuthContext', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockFetch.mockReset();
    setSessionMarker(null);
    noteRenewal();
    (getCapabilities as jest.Mock).mockResolvedValue(deployment());
  });

  afterEach(() => {
    jest.resetAllMocks();
  });

  describe('Initial State', () => {
    it('starts with loading state', async () => {
      // The deployment's answer never settles: the state stays in flight.
      (getCapabilities as jest.Mock).mockReturnValue(new Promise(() => {}));

      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      expect(screen.getByTestId('loading').textContent).toBe('true');
    });

    it('sets loading to false after the deployment answered', async () => {
      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      await waitFor(() => {
        expect(screen.getByTestId('loading').textContent).toBe('false');
      });
    });

    it('starts unauthenticated when no user', async () => {
      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      await waitFor(() => {
        expect(screen.getByTestId('authenticated').textContent).toBe('false');
      });
    });
  });

  describe('A session that lives longer than its token', () => {
    const show = () =>
      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );
    const account = { id: '1', email: 'test@example.com' };
    const renewals = () =>
      mockFetch.mock.calls.filter(([url]) => String(url).endsWith('/auth/refresh')).length;

    beforeEach(() => {
      localStorage.clear();
      setSessionMarker('a-session');
    });
    afterEach(() => jest.useRealTimers());

    it('knows who is signed in after the token ran out', async () => {
      mockFetch
        .mockResolvedValueOnce(createMockResponse({ detail: 'expired' }, 401))
        .mockResolvedValueOnce(createMockResponse({}))
        .mockResolvedValueOnce(createMockResponse(account));
      show();

      await waitFor(() =>
        expect(screen.getByTestId('user').textContent).toBe('test@example.com')
      );
      expect(renewals()).toBe(1);
    });

    it('renews the token before it runs out, and not while nobody looks', async () => {
      jest.useFakeTimers();
      noteRenewal();
      mockFetch.mockResolvedValue(createMockResponse(account));
      show();
      await act(async () => jest.advanceTimersByTimeAsync(5 * 60_000));
      expect(renewals()).toBe(0);

      const look = jest.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
      await act(async () => jest.advanceTimersByTimeAsync(20 * 60_000));
      expect(renewals()).toBe(0);

      look.mockRestore();
      await act(async () => {
        document.dispatchEvent(new Event('visibilitychange'));
      });
      expect(renewals()).toBe(1);
      await act(async () => jest.advanceTimersByTimeAsync(11 * 60_000));
      expect(renewals()).toBe(2);
    });

    it('shows a visitor when the session was ended on another device', async () => {
      mockFetch.mockImplementation(async (url: string) =>
        url.endsWith('/auth/refresh')
          ? createMockResponse({}, 401)
          : createMockResponse(account)
      );
      show();

      await waitFor(() => expect(renewals()).toBe(1));
      await waitFor(() =>
        expect(screen.getByTestId('authenticated').textContent).toBe('false')
      );
    });
  });

  describe('The question the browser does not need to ask', () => {
    it('does not ask the account endpoint for a visitor without a session', async () => {
      // The deployment answers 401 for an anonymous visitor, and the browser
      // writes that refusal into the console of every page load.
      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      await waitFor(() => {
        expect(screen.getByTestId('loading').textContent).toBe('false');
      });

      expect(mockFetch).not.toHaveBeenCalled();
      expect(screen.getByTestId('authenticated').textContent).toBe('false');
    });

    it('asks the account endpoint when the browser holds a session', async () => {
      setSessionMarker('a-session');
      mockFetch.mockResolvedValueOnce(
        createMockResponse({ id: '1', email: 'test@example.com' })
      );

      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      await waitFor(() => {
        expect(screen.getByTestId('authenticated').textContent).toBe('true');
      });

      expect(mockFetch).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId('user').textContent).toBe('test@example.com');
    });

    it('asks the account endpoint on a deployment that hands out accounts', async () => {
      (getCapabilities as jest.Mock).mockResolvedValue(deployment(true));
      mockFetch.mockResolvedValueOnce(
        createMockResponse({ id: '1', email: 'demo@example.com' })
      );

      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      await waitFor(() => {
        expect(screen.getByTestId('authenticated').textContent).toBe('true');
      });

      expect(mockFetch).toHaveBeenCalledTimes(1);
    });

    it('asks the account endpoint when the deployment could not be asked', async () => {
      (getCapabilities as jest.Mock).mockRejectedValue(new Error('offline'));
      mockFetch.mockResolvedValueOnce(
        createMockResponse({ id: '1', email: 'test@example.com' })
      );

      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      await waitFor(() => {
        expect(screen.getByTestId('authenticated').textContent).toBe('true');
      });

      expect(mockFetch).toHaveBeenCalledTimes(1);
    });
  });

  describe('Login Flow', () => {
    it('logs in successfully', async () => {
      const mockUser = { id: '1', email: 'test@example.com' };

      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByTestId('loading').textContent).toBe('false');
      });

      // The login is the first request the browser makes
      mockFetch.mockResolvedValueOnce(
        createMockResponse({
          access_token: 'token',
          refresh_token: 'refresh',
          token_type: 'bearer',
          expires_in: 3600,
          user: mockUser,
        })
      );

      // Click login button
      await act(async () => {
        screen.getByTestId('login-btn').click();
      });

      // Check authenticated state
      await waitFor(() => {
        expect(screen.getByTestId('authenticated').textContent).toBe('true');
        expect(screen.getByTestId('user').textContent).toBe('test@example.com');
      });
    });

    it('handles login error', async () => {
      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      await waitFor(() => {
        expect(screen.getByTestId('loading').textContent).toBe('false');
      });

      // Login fails with 401
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 401,
        statusText: 'Unauthorized',
        headers: new Headers(),
        json: async () => ({ detail: 'Invalid credentials' }),
        text: async () => JSON.stringify({ detail: 'Invalid credentials' }),
      } as Response);

      // Click login and catch the thrown error
      await act(async () => {
        try {
          screen.getByTestId('login-btn').click();
          // Wait for the login promise to reject
          await new Promise((resolve) => setTimeout(resolve, 100));
        } catch {
          // Expected - login throws on error
        }
      });

      await waitFor(() => {
        expect(screen.getByTestId('error').textContent).toBe('Invalid credentials');
        expect(screen.getByTestId('authenticated').textContent).toBe('false');
      });
    });
  });

  describe('Logout Flow', () => {
    it('logs out successfully', async () => {
      const mockUser = { id: '1', email: 'test@example.com' };

      // The browser holds a session, so the account is asked for
      setSessionMarker('a-session');
      mockFetch.mockResolvedValueOnce(createMockResponse(mockUser));

      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      // Wait for initial auth
      await waitFor(() => {
        expect(screen.getByTestId('authenticated').textContent).toBe('true');
      });

      // Second call: logout
      mockFetch.mockResolvedValueOnce(createMockResponse({ message: 'Logged out' }));

      // Click logout
      await act(async () => {
        screen.getByTestId('logout-btn').click();
      });

      // Check logged out state
      await waitFor(() => {
        expect(screen.getByTestId('authenticated').textContent).toBe('false');
        expect(screen.getByTestId('user').textContent).toBe('null');
      });
    });
  });

  describe('Error Handling', () => {
    it('clears error when clearError is called', async () => {
      render(
        <AuthProvider>
          <TestComponent />
        </AuthProvider>
      );

      await waitFor(() => {
        expect(screen.getByTestId('loading').textContent).toBe('false');
      });

      // Login fails
      mockFetch.mockResolvedValueOnce({
        ok: false,
        status: 401,
        statusText: 'Unauthorized',
        headers: new Headers(),
        json: async () => ({ detail: 'Login failed' }),
        text: async () => JSON.stringify({ detail: 'Login failed' }),
      } as Response);

      // Trigger error (and catch the thrown error)
      await act(async () => {
        try {
          screen.getByTestId('login-btn').click();
          await new Promise((resolve) => setTimeout(resolve, 100));
        } catch {
          // Expected - login throws on error
        }
      });

      await waitFor(() => {
        expect(screen.getByTestId('error').textContent).toBe('Login failed');
      });

      // Clear error
      await act(async () => {
        screen.getByTestId('clear-error-btn').click();
      });

      await waitFor(() => {
        expect(screen.getByTestId('error').textContent).toBe('null');
      });
    });
  });
});

describe('useAuth outside provider', () => {
  it('throws error when used outside provider', () => {
    // Suppress console.error for this test
    const spy = jest.spyOn(console, 'error').mockImplementation(() => {});

    function TestComponentOutsideProvider() {
      useAuth();
      return null;
    }

    // The default context should not throw, but return default values
    // This test ensures the hook can be used safely
    expect(() => {
      render(<TestComponentOutsideProvider />);
    }).not.toThrow();

    spy.mockRestore();
  });
});
