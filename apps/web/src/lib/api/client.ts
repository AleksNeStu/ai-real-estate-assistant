/**
 * Base API client utilities: URL resolution, auth headers, error handling, fetch wrappers.
 *
 * All domain modules import from this file for shared infrastructure.
 */

import { errorReason, readableDetail, type ErrorReason } from './error-detail';

/**
 * Error category for classification and handling.
 */
export type ApiErrorCategory =
  | 'network' // Connection failed, offline, DNS issues
  | 'timeout' // Request timed out
  | 'auth' // 401/403 authentication/authorization errors
  | 'validation' // 400/422 client-side validation errors
  | 'not_found' // 404 resource not found
  | 'rate_limit' // 429 too many requests
  | 'server' // 500+ server-side errors
  | 'unknown'; // Unclassified errors

/**
 * Custom error class for API errors that includes request_id for correlation
 * and error categorization for better handling strategies.
 *
 * @example
 * ```ts
 * try {
 *   await searchProperties({ query: "test" });
 * } catch (e) {
 *   if (e instanceof ApiError) {
 *     if (e.isRetryable) {
 *       // Implement retry logic
 *     }
 *     if (e.category === "auth") {
 *       // Redirect to login
 *     }
 *   }
 * }
 * ```
 */
export class ApiError extends Error {
  public readonly category: ApiErrorCategory;
  public readonly isRetryable: boolean;
  /** The reason the backend names, when it names one ("model_budget_spent"). */
  public readonly code?: string;
  /** Seconds until the request is worth repeating, when the backend says. */
  public readonly retryAfter?: number;
  /** What else the backend said with the code. */
  public readonly detail?: object;

  constructor(
    message: string,
    public readonly status: number,
    public readonly request_id?: string,
    category?: ApiErrorCategory,
    reason?: ErrorReason
  ) {
    super(message);
    this.name = 'ApiError';
    this.code = reason?.code;
    this.retryAfter = reason?.retryAfter;
    this.detail = reason?.detail;

    // Determine category if not provided
    this.category = category ?? ApiError.categorizeStatus(status);

    // Determine if error is retryable
    this.isRetryable = ApiError.isRetryableCategory(this.category, status);
  }

  /**
   * Categorize error based on HTTP status code.
   */
  static categorizeStatus(status: number): ApiErrorCategory {
    if (status === 0) return 'network';
    if (status === 401 || status === 403) return 'auth';
    if (status === 404) return 'not_found';
    if (status === 408 || status === 504) return 'timeout';
    if (status === 429) return 'rate_limit';
    if (status === 400 || status === 422) return 'validation';
    if (status >= 500) return 'server';
    return 'unknown';
  }

  /**
   * Determine if an error category is generally retryable.
   * Network errors, timeouts, rate limits, and some server errors may be retried.
   */
  static isRetryableCategory(category: ApiErrorCategory, status: number): boolean {
    switch (category) {
      case 'network':
      case 'timeout':
      case 'rate_limit':
        return true;
      case 'server':
        // 503 Service Unavailable and 502 Bad Gateway are often transient
        return status === 502 || status === 503;
      default:
        return false;
    }
  }

  /**
   * Create a network error (for fetch failures, offline, etc.)
   */
  static networkError(originalError?: Error): ApiError {
    const message = originalError?.message || 'Network request failed. Check your connection.';
    const error = new ApiError(message, 0, undefined, 'network');
    if (originalError) {
      error.cause = originalError;
    }
    return error;
  }

  /**
   * Create a timeout error.
   */
  static timeoutError(request_id?: string): ApiError {
    return new ApiError('Request timed out. Please try again.', 408, request_id, 'timeout');
  }
}

export function getApiUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || '/api/v1';
}

/**
 * The CSRF token the backend set at sign-in, read back from the cookie.
 *
 * The cookie is deliberately not httpOnly - the browser has to be able to
 * read it and send it back as the `X-CSRF-Token` header, which is the
 * double-submit pattern the backend enforces in production.
 */
export function getCsrfToken(): string | undefined {
  if (typeof document === 'undefined') return undefined;
  const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]*)/);
  const token = match?.[1];
  return token ? decodeURIComponent(token) : undefined;
}

export function buildAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};

  // The identity of the caller is NOT a header. It is the session cookie:
  // the backend reads the token, resolves the account behind it, and scopes
  // the request to that account. A header that named the account would be an
  // assertion - anybody could put any address in it - so the browser does
  // not send one, and the proxy does not forward one.

  // The CSRF double-submit: the backend compares this header with the
  // csrf_token cookie it set at sign-in. Without the header, a deployment
  // that runs with ENVIRONMENT=production answers every state-changing
  // request with 403 - the login, the search, the chat.
  const csrfToken = getCsrfToken();
  if (csrfToken) headers['X-CSRF-Token'] = csrfToken;

  return headers;
}

export function buildHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };

  return { ...headers, ...buildAuthHeaders(), ...(extra || {}) };
}

export function buildMultipartHeaders(extra?: Record<string, string>): Record<string, string> {
  return { ...buildAuthHeaders(), ...(extra || {}) };
}

const RENEWED_AT = 'session-renewed-at';
/** The token lives for fifteen minutes. It is renewed while it still works. */
const RENEW_AFTER = 10 * 60_000;
/** A refusal this soon after a renewal is about something else. */
const FRESH_FOR = 60_000;

/** When the session got its last token. The beginning of time when nobody knows. */
function renewedAt(): number {
  try {
    return Number(localStorage.getItem(RENEWED_AT));
  } catch {
    return 0;
  }
}

/** The session has a new token: after a sign-in, and after each renewal. All tabs read it. */
export function noteRenewal(): void {
  try {
    localStorage.setItem(RENEWED_AT, String(Date.now()));
  } catch {
    // A browser that stores nothing renews more often than it has to.
  }
}

export const isRenewalDue = (): boolean => Date.now() - renewedAt() >= RENEW_AFTER;

export type Renewal = 'renewed' | 'ended' | 'unreachable';

let renewal: Promise<Renewal> | null = null;

async function renew(asked: number): Promise<Renewal> {
  // A refresh token works once. The tab that was first has it, and shares the new one.
  if (renewedAt() > asked) return 'renewed';
  try {
    const { ok, status } = await fetch(`${getApiUrl()}/auth/refresh`, {
      method: 'POST',
      headers: buildAuthHeaders(),
      credentials: 'include',
    });
    if (ok) {
      noteRenewal();
      return 'renewed';
    }
    if (status !== 401) return 'unreachable';
    // Ended from another device. Without its mark no page asks for it again.
    document.cookie = 'csrf_token=; path=/; max-age=0';
    return 'ended';
  } catch {
    return 'unreachable';
  }
}

/** Get a new token for a session that lives longer than its token. One tab at a time. */
export function renewSession(asked = Date.now()): Promise<Renewal> {
  const turn = () => renew(asked);
  renewal ??= (navigator.locks ? navigator.locks.request(RENEWED_AT, turn) : turn()).finally(
    () => (renewal = null)
  );
  return renewal;
}

/**
 * Perform a request, with network failures as an ApiError. One that is refused
 * because the token ran out renews the session and is sent again.
 */
export async function safeFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const asked = Date.now();
  const response = await reach(input, init);
  if (response.status !== 401 || !getCsrfToken()) return response;
  const renewed = renewedAt();
  if (renewed <= asked && Date.now() - renewed < FRESH_FOR) return response;
  if ((await renewSession(asked)) !== 'renewed') return response;
  return reach(input, { ...init, headers: { ...init?.headers, ...buildAuthHeaders() } });
}

async function reach(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init);
  } catch (error) {
    // Network errors (offline, DNS, CORS, etc.)
    throw ApiError.networkError(error instanceof Error ? error : undefined);
  }
}

export async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const errorText = await response.text().catch(() => '');
    const headers = (response as unknown as { headers?: { get?: (name: string) => string | null } })
      .headers;
    const requestId =
      headers && typeof headers.get === 'function'
        ? headers.get('X-Request-ID') || undefined
        : undefined;
    const message = readableDetail(errorText, response.status);
    throw new ApiError(
      message,
      response.status,
      requestId || undefined,
      undefined,
      errorReason(errorText)
    );
  }
  return response.json();
}
