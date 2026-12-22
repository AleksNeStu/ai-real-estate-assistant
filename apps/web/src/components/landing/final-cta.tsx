import { getTranslations } from 'next-intl/server';

import { SearchForm } from '@/components/landing/search-form';
import { Section } from '@/components/landing/section';

/**
 * The closing ask: the same action the hero made, for the visitor who read
 * the page to the end, on the hero's own ground. One field, one teal button,
 * no new promise.
 */
export async function FinalCta({ locale }: { locale: string }) {
  const t = await getTranslations('landing.finalCta');

  return (
    <Section id="start" tone="hero" reveal>
      <div className="flex flex-col items-start gap-5">
        <h2 className="m-0 text-section font-semibold lg:text-hero">{t('title')}</h2>
        <p className="m-0 max-w-2xl text-lede text-muted-foreground">{t('body')}</p>
        <SearchForm locale={locale} />
      </div>
    </Section>
  );
}
