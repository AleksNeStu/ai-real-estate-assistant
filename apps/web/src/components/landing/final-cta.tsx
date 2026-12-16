import { getTranslations } from 'next-intl/server';

import { SearchForm } from '@/components/landing/search-form';

/**
 * The closing ask: the same action the hero made, for the visitor who read
 * the page to the end. One field, one teal button, no new promise.
 */
export async function FinalCta({ locale }: { locale: string }) {
  const t = await getTranslations('landing.finalCta');

  return (
    <section id="start" className="mx-auto w-full max-w-page scroll-mt-16 px-6 pt-24">
      <div className="flex flex-col items-start gap-5 border-t border-foreground pt-10">
        <h2 className="m-0 text-section font-semibold">{t('title')}</h2>
        <p className="m-0 max-w-2xl text-lede text-muted-foreground">{t('body')}</p>
        <SearchForm locale={locale} />
      </div>
    </section>
  );
}
