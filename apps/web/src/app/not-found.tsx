import Link from 'next/link';
import { Home, Search } from 'lucide-react';
import { getTranslations } from 'next-intl/server';

import { Button } from '@/components/ui/button';
import { hasPage } from '@/lib/distribution';

/**
 * Custom 404 page.
 *
 * The copy comes from the catalogue, so the page reads in the language of the
 * site even when it is rendered outside a `[locale]` segment.
 */
export default async function NotFound() {
  const t = await getTranslations('error');
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] p-8 text-center">
      <h1 className="mb-4 font-mono text-display font-medium text-muted-foreground/30">404</h1>
      <h2 className="text-h3 font-semibold mb-2">{t('notFound')}</h2>
      <p className="text-muted-foreground mb-6 max-w-md">{t('pageNotFoundDescription')}</p>
      <div className="flex gap-3">
        <Button asChild className="gap-2">
          <Link href="/">
            <Home className="size-4" aria-hidden="true" />
            {t('goHome')}
          </Link>
        </Button>
        {hasPage('/search') && (
          <Button asChild variant="outline" className="gap-2">
            <Link href="/search">
              <Search className="size-4" aria-hidden="true" />
              {t('searchProperties')}
            </Link>
          </Button>
        )}
      </div>
    </div>
  );
}
