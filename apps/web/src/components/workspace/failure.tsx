'use client';

import { useTranslations } from 'next-intl';

import { ErrorState } from '@/components/ui/states';
import { userErrorMessage } from '@/lib/api';

/**
 * What a request failed with, as a sentence for the person at the screen.
 *
 * The screens keep the error itself and turn it into words here, when it is
 * drawn: the words depend on the language, the request does not.
 */
export function FailureNote({ error }: { error: unknown }) {
  const t = useTranslations('error');
  if (!error) return null;
  return (
    <p className="m-0 text-app text-destructive" role="alert">
      {typeof error === 'string' ? error : userErrorMessage(error, t)}
    </p>
  );
}

/** The same, in the place of what could not be read. */
export function LoadFailure({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const t = useTranslations('error');
  const tCommon = useTranslations('common');
  return (
    <ErrorState
      title={userErrorMessage(error, t)}
      onRetry={onRetry}
      retryLabel={tCommon('retry')}
    />
  );
}
