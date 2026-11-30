import { act, fireEvent, render, screen } from '@testing-library/react';

import { CookieConsent, CookieSettingsLink } from '../cookie-consent';
import { CONSENT_COOKIE, getConsent, hasAnalyticsConsent, onConsentChange } from '@/lib/consent';

function clearCookies() {
  for (const part of document.cookie.split(';')) {
    const name = part.split('=')[0]?.trim();
    if (name) document.cookie = `${name}=; Path=/; Max-Age=0`;
  }
}

function setGpc(value: boolean | undefined) {
  Object.defineProperty(navigator, 'globalPrivacyControl', {
    value,
    configurable: true,
  });
}

describe('CookieConsent', () => {
  beforeEach(() => {
    clearCookies();
    setGpc(undefined);
  });

  it('asks a first-time visitor, with reject and accept of equal weight', () => {
    render(<CookieConsent />);
    const reject = screen.getByRole('button', { name: 'Reject' });
    const accept = screen.getByRole('button', { name: 'Accept' });
    expect(reject.className).toBe(accept.className);
    expect(hasAnalyticsConsent()).toBe(false);
  });

  it('records a yes, tells the listeners and closes', () => {
    const seen: boolean[] = [];
    const stop = onConsentChange((state) => seen.push(Boolean(state?.analytics)));
    render(<CookieConsent />);

    fireEvent.click(screen.getByRole('button', { name: 'Accept' }));

    expect(hasAnalyticsConsent()).toBe(true);
    expect(document.cookie).toContain(`${CONSENT_COOKIE}=`);
    expect(seen).toEqual([true]);
    expect(screen.queryByTestId('cookie-consent')).not.toBeInTheDocument();
    stop();
  });

  it('a no removes the analytics cookie left from before', () => {
    document.cookie = 'visitor_id=old; Path=/';
    render(<CookieConsent />);

    fireEvent.click(screen.getByRole('button', { name: 'Reject' }));

    expect(getConsent()?.analytics).toBe(false);
    expect(document.cookie).not.toContain('visitor_id=old');
  });

  it('Global Privacy Control answers no without asking', () => {
    setGpc(true);
    render(<CookieConsent />);
    expect(screen.queryByTestId('cookie-consent')).not.toBeInTheDocument();
    expect(getConsent()?.analytics).toBe(false);
  });

  it('stays closed once answered, and the footer link reopens the choice', () => {
    render(
      <>
        <CookieConsent />
        <CookieSettingsLink />
      </>
    );
    fireEvent.click(screen.getByRole('button', { name: 'Reject' }));
    expect(screen.queryByTestId('cookie-consent')).not.toBeInTheDocument();

    act(() => {
      fireEvent.click(screen.getByRole('button', { name: 'Cookie settings' }));
    });
    const analytics = screen.getByRole('checkbox', { name: 'Analytics' });
    expect(analytics).not.toBeChecked();

    fireEvent.click(analytics);
    fireEvent.click(screen.getByRole('button', { name: 'Save my choice' }));
    expect(hasAnalyticsConsent()).toBe(true);
  });

  it('ignores a record of an older version', () => {
    document.cookie = `${CONSENT_COOKIE}=${encodeURIComponent(
      JSON.stringify({ analytics: true, version: 0 })
    )}; Path=/`;
    expect(getConsent()).toBeNull();
  });
});
