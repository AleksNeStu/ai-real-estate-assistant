import { getTranslations } from 'next-intl/server';

import { SearchForm } from '@/components/landing/search-form';
import { Walkthrough } from '@/components/landing/walkthrough/walkthrough';
import { metrics } from '@/lib/metrics';
import { LANDING_SLOTS, withSlot } from '@/lib/utm';

/**
 * The hero of the landing.
 *
 * The first screen answers three questions and no more: what this is, who it
 * is for, and what the button does. The promise and the one action sit on
 * top; under them the walkthrough shows the path from a sentence to the
 * official price in the product's own interface. The secondary paths (the
 * hosted tier, the studio, the repository) live further down the page and in
 * the top bar, so the first screen has one action.
 */
export async function Hero({ locale }: { locale: string }) {
  const t = await getTranslations('landing');

  const chips = [2, 3, 4, 6].map((index) => ({
    label: t(`chips.${index}`),
    href: withSlot(
      `/${locale}/search?q=${encodeURIComponent(t(`chips.${index}`))}`,
      LANDING_SLOTS.chips
    ),
  }));

  /**
   * The three numbers of the first screen.
   *
   * Two of them are read off the repository - the providers the registry
   * holds and the languages the catalogues carry - because a number written
   * into a message catalogue is a number that rots. The snapshot they come
   * from is asserted against the registry by the drift guard.
   *
   * The third one is a product claim, not a measurement: the demo answers
   * without an account and without a key.
   */
  const stats = [
    { value: String(metrics.product.languages), label: t('hero.statLanguagesLabel') },
    { value: String(metrics.product.providers), label: t('hero.statProvidersLabel') },
    { value: t('hero.statNoKeys'), label: t('hero.statNoKeysLabel') },
  ];

  return (
    <section className="hero-ground border-b border-border">
      <div className="mx-auto flex max-w-page flex-col gap-12 px-6 pb-20 pt-16 lg:pt-20">
        <div className="grid grid-cols-1 items-end gap-10 lg:grid-cols-[minmax(0,1fr)_300px]">
          <div className="flex flex-col gap-6">
            <h1 className="max-w-3xl text-section font-semibold lg:text-hero">{t('hero.title')}</h1>
            <p className="max-w-2xl text-lede text-muted-foreground">{t('hero.body')}</p>
            {/* The one teal action of the first view. */}
            <SearchForm locale={locale} defaultQuery={t('chips.1')} asTool />
            {/* Other questions for the same field, so they stand under it. */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="mr-1 text-label text-muted-foreground">{t('chips.label')}</span>
              {chips.map((chip, position) => (
                <a
                  key={chip.label}
                  href={chip.href}
                  className={`${position >= 2 ? 'hidden md:inline-flex' : 'inline-flex'} min-h-10 items-center rounded-full border border-border bg-card px-3 py-2 text-label text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring`}
                >
                  {chip.label}
                </a>
              ))}
            </div>
            <p className="m-0 text-label text-muted-foreground">{t('hero.demoNote')}</p>
          </div>

          <dl className="m-0 grid grid-cols-3 gap-4 border-t border-border pt-5 lg:grid-cols-1 lg:gap-0 lg:border-t-0 lg:pt-0">
            {stats.map((stat) => (
              <div
                key={stat.label}
                className="flex flex-col-reverse lg:flex-row-reverse lg:items-baseline lg:justify-end lg:gap-3 lg:border-t lg:border-border lg:py-3"
              >
                <dt className="text-annot text-muted-foreground">{stat.label}</dt>
                <dd className="m-0 font-mono text-h3 font-semibold lg:w-10">{stat.value}</dd>
              </div>
            ))}
          </dl>
        </div>

        <Walkthrough locale={locale} />
      </div>
    </section>
  );
}
