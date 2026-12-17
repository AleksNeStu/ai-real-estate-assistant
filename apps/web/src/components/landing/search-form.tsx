import { getTranslations } from 'next-intl/server';
import { Search } from 'lucide-react';

import { Button } from '@/components/ui/button';

/**
 * The search field of the landing - the product's one action.
 *
 * It is a plain GET form to the search route, so it works before any script
 * has loaded. The hero and the closing section both use it: the landing asks
 * for the same thing at the top and at the end, and nothing else in teal.
 */
export async function SearchForm({
  locale,
  defaultQuery,
}: {
  locale: string;
  defaultQuery?: string;
}) {
  const t = await getTranslations('landing.hero');

  return (
    <form
      action={`/${locale}/search`}
      method="get"
      className="flex w-full max-w-2xl flex-col gap-1.5 rounded-xl border border-border bg-background p-1.5 sm:flex-row"
    >
      <label className="flex min-w-0 flex-1 items-center gap-2.5 px-2.5">
        <Search className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
        <span className="sr-only">{t('placeholder')}</span>
        <input
          name="q"
          type="search"
          defaultValue={defaultQuery}
          placeholder={t('placeholder')}
          className="h-11 w-full min-w-0 border-0 bg-transparent text-body text-foreground focus-visible:outline-2 focus-visible:outline-ring placeholder:text-muted-foreground"
        />
      </label>
      <Button type="submit" className="h-11 w-full gap-2 px-4.5 text-body sm:w-auto">
        {t('ctaSearch')} →
      </Button>
    </form>
  );
}
