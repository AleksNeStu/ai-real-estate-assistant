'use client';

import { useEffect } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Link } from '@/i18n/navigation';
import { pageShellClass } from '@/components/ui/page-shell';
import { reloadForNewBuild } from '@/lib/stale-build';
import { cn } from '@/lib/utils';

/**
 * Next.js App Router error boundary.
 *
 * It catches a runtime error in any page and shows a fallback. The copy is
 * the design's: the title says what is true - the chat is unavailable, the
 * rest of the demo still works - and the digest is printed in mono, because
 * the digest is data and the operator needs it to find the failure in the
 * logs.
 *
 * This copy lives in the `[locale]` segment so it can use the catalogue; the
 * root `app/error.tsx` stays in English because it renders outside the
 * intl provider, when even the provider itself may be the thing that broke.
 */
export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const t = useTranslations('designStates');

  // A tab from before the last release: load it anew instead of an apology.
  useEffect(() => {
    reloadForNewBuild(error);
  }, [error]);

  return (
    <div className={cn(pageShellClass('page', true), 'items-start gap-5 pt-24')}>
      <h1 className="m-0 text-section font-semibold">
        {t('error.title')}
      </h1>
      <p className="m-0 max-w-xl text-body text-muted-foreground">
        {t('error.body')}
      </p>
      {error.digest && (
        <p className="m-0 font-mono text-annot leading-4 text-muted-foreground">
          {t('error.id', { id: error.digest })}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" onClick={reset}>
          {t('error.retry')}
        </Button>
        <Button asChild variant="outline">
          <Link href="/">{t('notFound.ctaHome')}</Link>
        </Button>
      </div>
    </div>
  );
}
