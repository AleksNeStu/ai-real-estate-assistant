'use client';

import { useCallback, useState } from 'react';
import { useTranslations } from 'next-intl';

import { userErrorMessage } from '@/lib/api/error-message';
import { getToolHint } from '@/lib/tool-hints';

/**
 * One call of a tool: its result, its loading state and its failure.
 *
 * Every section of the console ran the same try / catch / finally by hand
 * and printed the server's own text on failure. Here the failure is the
 * sentence for the visitor, and the hint (which setting turns a switched-off
 * tool on) is read from the server's text, which never reaches the screen.
 */
export function useToolCall<T>() {
  const t = useTranslations('pages.tools');
  const tError = useTranslations('error');
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [hint, setHint] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const run = useCallback(
    async (call: () => Promise<T>) => {
      setError(null);
      setHint(null);
      setLoading(true);
      try {
        setData(await call());
      } catch (failure: unknown) {
        const raw = failure instanceof Error ? failure.message : String(failure);
        setError(userErrorMessage(failure, tError));
        setHint(getToolHint(raw, t));
        setData(null);
      } finally {
        setLoading(false);
      }
    },
    [t, tError]
  );

  /** A failure found before anything was sent: an empty or invalid field. */
  const invalid = useCallback((message: string) => {
    setError(message);
    setHint(null);
    setData(null);
  }, []);

  return { data, setData, error, hint, loading, run, invalid };
}
