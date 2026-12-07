/**
 * What a visitor reads when a request fails.
 *
 * The text the backend sends is for the logs, not for the screen: it is
 * English, it can be a validation dump, and behind a proxy it can be a whole
 * HTML page. The screen says what happened in the visitor's language, by the
 * category of the failure; the backend's own words stay on the error (and the
 * request id stays on it, so a report can be correlated).
 */
import { ApiError, type ApiErrorCategory } from './client';
import { isPlainSentence } from './error-detail';

export { isPlainSentence, readableDetail } from './error-detail';

/** The translator of the `error.categories` namespace. */
export type ErrorTranslator = (key: string) => string;

const CATEGORY_KEYS: Record<ApiErrorCategory, string> = {
  network: 'categories.network',
  timeout: 'categories.timeout',
  auth: 'categories.auth',
  validation: 'categories.validation',
  not_found: 'categories.not_found',
  rate_limit: 'categories.rate_limit',
  server: 'categories.server',
  unknown: 'categories.unknown',
};

/**
 * The sentence for an error, in the visitor's language.
 *
 * A validation failure keeps the backend's message when it is a short plain
 * sentence - "City is required" says more than "check the form" - and falls
 * back to the category sentence otherwise.
 */
export function userErrorMessage(error: unknown, t: ErrorTranslator): string {
  if (error instanceof ApiError) {
    if (error.category === 'validation' && isPlainSentence(error.message)) {
      return error.message;
    }
    return t(CATEGORY_KEYS[error.category]);
  }
  return t(CATEGORY_KEYS.unknown);
}
