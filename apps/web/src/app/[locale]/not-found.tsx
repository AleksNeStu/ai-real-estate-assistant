import { getTranslations } from 'next-intl/server';

import { Button } from '@/components/ui/button';
import { Link } from '@/i18n/navigation';
import { hasPage } from '@/lib/distribution';
import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';

/**
 * The 404 page.
 *
 * The number is the headline and it is set in mono: it is data, and data is
 * set in the mono face. The page says what happened and offers the two ways
 * forward - back into the product, or back to the front page.
 *
 * This copy lives in the `[locale]` segment so it can use the catalogue; the
 * root `app/not-found.tsx` stays in English because it renders outside the
 * intl provider.
 */
export default async function NotFound() {
  const t = await getTranslations('designStates');

  return (
    <div className={cn(pageShellClass('page', true), 'items-start gap-5 pt-24')}>
      <span className="font-mono text-display font-medium text-foreground">
        {t('notFound.code')}
      </span>
      <h1 className="m-0 text-section font-semibold">
        {t('notFound.title')}
      </h1>
      <p className="m-0 max-w-xl text-body text-muted-foreground">
        {t('notFound.body')}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        {hasPage('/search') && (
          <Button asChild>
            <Link href="/search">{t('notFound.ctaSearch')}</Link>
          </Button>
        )}
        <Button asChild variant="outline">
          <Link href="/">{t('notFound.ctaHome')}</Link>
        </Button>
      </div>
    </div>
  );
}
