/**
 * Cookie consent.
 *
 * The deployment sets two kinds of storage:
 *
 * - **Necessary** - the session (`access_token`, `refresh_token`), the CSRF
 *   token, the OAuth flow cookies, the chosen language (`NEXT_LOCALE`) and
 *   this consent record itself. They make the site work and need no consent.
 * - **Analytics** - the `visitor_id` cookie that ties the clicks of one
 *   visitor together for the lead board, and the error tracker's session
 *   replay. They need consent (ePrivacy art. 5(3); RODO / GDPR art. 6(1)(a)).
 *
 * Until the visitor answers, analytics is off. A browser that sends Global
 * Privacy Control starts as "no". The answer is stored in a first-party,
 * necessary cookie for 180 days, and it can be changed at any time from the
 * "Cookie settings" link in the footer.
 */

export const CONSENT_COOKIE = 'cookie_consent';
/** Bump when the categories change, so every visitor is asked again. */
export const CONSENT_VERSION = 1;
const CONSENT_MAX_AGE_SECONDS = 180 * 24 * 60 * 60;

export interface ConsentState {
  analytics: boolean;
  /** When the visitor answered (ISO). */
  decidedAt: string;
  version: number;
}

type Listener = (state: ConsentState | null) => void;
const listeners = new Set<Listener>();

/** Event the "Cookie settings" link dispatches to reopen the banner. */
export const OPEN_CONSENT_EVENT = 'cookie-consent:open';

function readCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  for (const part of document.cookie.split(';')) {
    const [key, ...rest] = part.trim().split('=');
    if (key === name) return decodeURIComponent(rest.join('='));
  }
  return null;
}

/** The visitor's answer, or null when they have not answered (or it is outdated). */
export function getConsent(): ConsentState | null {
  const raw = readCookie(CONSENT_COOKIE);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<ConsentState>;
    if (parsed.version !== CONSENT_VERSION || typeof parsed.analytics !== 'boolean') return null;
    return {
      analytics: parsed.analytics,
      decidedAt: String(parsed.decidedAt ?? ''),
      version: CONSENT_VERSION,
    };
  } catch {
    return null;
  }
}

/** True only when the visitor said yes to analytics. */
export function hasAnalyticsConsent(): boolean {
  return getConsent()?.analytics === true;
}

/** The browser asks not to be tracked (Global Privacy Control). */
export function globalPrivacyControl(): boolean {
  if (typeof navigator === 'undefined') return false;
  return (navigator as Navigator & { globalPrivacyControl?: boolean }).globalPrivacyControl === true;
}

/** Store the visitor's answer and tell every listener. */
export function setConsent(analytics: boolean): ConsentState {
  const state: ConsentState = {
    analytics,
    decidedAt: new Date().toISOString(),
    version: CONSENT_VERSION,
  };
  if (typeof document !== 'undefined') {
    const secure = typeof location !== 'undefined' && location.protocol === 'https:' ? '; Secure' : '';
    document.cookie = `${CONSENT_COOKIE}=${encodeURIComponent(JSON.stringify(state))}; Path=/; Max-Age=${CONSENT_MAX_AGE_SECONDS}; SameSite=Lax${secure}`;
    if (!analytics) {
      // A withdrawn consent takes the analytics cookie with it.
      document.cookie = 'visitor_id=; Path=/; Max-Age=0; SameSite=Lax';
    }
  }
  listeners.forEach((listener) => listener(state));
  return state;
}

/** Run `listener` whenever the answer changes; returns the unsubscribe. */
export function onConsentChange(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Reopen the banner (the footer's "Cookie settings" link). */
export function openConsentSettings(): void {
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(OPEN_CONSENT_EVENT));
}
