/**
 * Why there is no answer from a model, in the visitor's words.
 *
 * The backend names the reason with a code (`utils/model_errors.py`); each one
 * has a title, a sentence that says what to do, and whether the visitor's own
 * key is a way out.
 */
import { ApiError } from '@/lib/api/client';

const REASONS: Record<string, { message: string; ownKey: boolean }> = {
  model_not_configured: { message: 'notConfigured', ownKey: true },
  model_budget_spent: { message: 'budgetSpent', ownKey: true },
  visitor_limit: { message: 'visitorLimit', ownKey: true },
  own_key_invalid: { message: 'ownKeyRefused', ownKey: false },
  own_key_refused: { message: 'ownKeyRefused', ownKey: false },
  own_key_limit: { message: 'ownKeyLimit', ownKey: false },
  model_unavailable: { message: 'unavailable', ownKey: true },
};

export interface NoAnswer {
  /** The key under `model.reasons`. */
  message: string;
  /** True when the visitor's own key would answer. */
  ownKey: boolean;
  /** When to come back, as "in 3 hours" - only when the backend says. */
  when: string;
}

/** "in 3 hours", "za 20 minut" - from the seconds the backend gives. */
export function comeBack(seconds: number | undefined, locale: string): string {
  const format = new Intl.RelativeTimeFormat(locale, { numeric: 'always' });
  const minutes = Math.max(1, Math.ceil((seconds ?? 3600) / 60));
  return minutes < 90
    ? format.format(minutes, 'minute')
    : format.format(Math.round(minutes / 60), 'hour');
}

/** The reason an error carries, or null when it is an error of another kind. */
export function noAnswerOf(error: unknown, locale: string): NoAnswer | null {
  const code = error instanceof ApiError ? error.code : undefined;
  const reason = code ? REASONS[code] : undefined;
  if (!reason) return null;
  return { ...reason, when: comeBack((error as ApiError).retryAfter, locale) };
}
