'use client';

import { AlertTriangle, RefreshCw, Home } from 'lucide-react';
import Link from 'next/link';
import { NextIntlClientProvider, useTranslations } from 'next-intl';
import messages from '../../messages/en.json';
import { Button } from '@/components/ui/button';

/**
 * Next.js App Router error boundary (Task #68).
 * Catches runtime errors in any page and shows a fallback UI.
 *
 * This boundary sits above the `[locale]` segment, so it renders outside the
 * intl provider of the locale layout — and it has to keep working when the
 * provider itself is the thing that broke. The copy therefore comes from the
 * catalogue, but through a provider of its own: the fallback must never
 * depend on the part of the app that just failed.
 */
function ErrorFallback({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const t = useTranslations('error');
  const tCommon = useTranslations('common');
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] p-8 text-center">
      <AlertTriangle className="mb-6 size-16 text-destructive" />
      <h1 className="mb-2 text-title font-semibold tracking-tight">{t('generic')}</h1>
      <p className="text-muted-foreground mb-2 max-w-md">
        {error.message || t('unexpectedError')}
      </p>
      {error.digest && (
        <p className="text-annot text-muted-foreground mb-6">
          {t('errorId', { id: error.digest })}
        </p>
      )}
      <div className="flex gap-3">
        <Button type="button" onClick={reset} className="gap-2">
          <RefreshCw className="size-4" aria-hidden="true" />
          {tCommon('tryAgain')}
        </Button>
        <Button asChild variant="outline" className="gap-2">
          <Link href="/">
            <Home className="size-4" aria-hidden="true" />
            {t('goHome')}
          </Link>
        </Button>
      </div>
    </div>
  );
}

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <NextIntlClientProvider locale="en" messages={messages}>
      <ErrorFallback error={error} reset={reset} />
    </NextIntlClientProvider>
  );
}
