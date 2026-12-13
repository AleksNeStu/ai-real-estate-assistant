import { getTranslations } from 'next-intl/server';
import { Search } from 'lucide-react';

import { HeroInstrument } from '@/components/landing/hero-instrument';
import { Button } from '@/components/ui/button';
import { GitHubStarButton } from '@/components/shell/github-star-button';
import { OutboundLink } from '@/components/shell/outbound-link';
import { metrics } from '@/lib/metrics';
import { LANDING_SLOTS, withSlot, withUtm } from '@/lib/utm';

/**
 * The hero of the landing.
 *
 * Two columns: the promise and the instrument. The instrument is not a
 * picture of the product - it is the product, running the demo query against
 * the live catalogue.
 *
 * The first screen answers three questions and no more: what this is, how to
 * try it now, and where the paid version is. The open-source material (the
 * licence, the fork, the commands) belongs further down the page, where the
 * open-source section carries it.
 */
export async function Hero({ locale }: { locale: string }) {
  const t = await getTranslations('landing');

  const chips = [1, 2, 3, 4, 5, 6].map((index) => ({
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
   * into a message catalogue is a number that rots: the registry grew a
   * provider and the landing page kept saying eighteen. The snapshot they
   * come from is asserted against the registry by the drift guard, so the
   * tile cannot show a number the product does not have.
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
    <>
      <section className="border-b border-border">
        <div className="mx-auto grid max-w-page grid-cols-1 items-stretch gap-14 px-6 pb-16 pt-18 lg:grid-cols-[minmax(0,1fr)_600px]">
          <div className="flex flex-col gap-6 pt-3">
            <h1 className="text-section font-semibold lg:text-hero">{t('hero.title')}</h1>
            <p className="max-w-2xl text-lede text-muted-foreground">{t('hero.body')}</p>

            <form
              action={`/${locale}/search`}
              method="get"
              className="flex flex-col gap-1.5 rounded-xl border border-border bg-background p-1.5 sm:flex-row"
            >
              <label className="flex min-w-0 flex-1 items-center gap-2.5 px-2.5">
                <Search className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                <span className="sr-only">{t('hero.placeholder')}</span>
                <input
                  name="q"
                  type="search"
                  defaultValue={t('chips.1')}
                  placeholder={t('hero.placeholder')}
                  className="h-11 w-full min-w-0 border-0 bg-transparent text-body text-foreground focus-visible:outline-2 focus-visible:outline-ring placeholder:text-muted-foreground"
                />
              </label>
              {/* The one teal action of the first view. */}
              <Button type="submit" className="h-11 w-full gap-2 px-4.5 text-body sm:w-auto">
                {t('hero.ctaSearch')} →
              </Button>
            </form>

            <div className="flex flex-wrap items-center gap-4.5 text-app font-medium">
              <a href="#hosted" className="inline-flex min-h-11 items-center text-foreground hover:underline sm:min-h-0">
                {t('hero.ctaHosted')} →
              </a>
              <OutboundLink
                outboundTarget="nestlab"
                campaign="studio"
                slot={LANDING_SLOTS.heroTalk}
                href={withUtm('https://nestlab.tech/services', {
                  medium: 'landing',
                  campaign: 'studio',
                  content: LANDING_SLOTS.heroTalk,
                })}
                className="inline-flex min-h-11 items-center text-foreground hover:underline sm:min-h-0"
              >
                {t('hero.ctaTalk')} →
              </OutboundLink>
              <GitHubStarButton slot={LANDING_SLOTS.heroStar} medium="landing" size="compact" />
            </div>

            <div className="mt-auto grid grid-cols-3 gap-4 border-t border-border pt-5 sm:gap-7">
              {stats.map((stat) => (
                <div key={stat.label} className="flex flex-col">
                  <span className="font-mono text-h3 font-semibold">{stat.value}</span>
                  <span className="text-annot text-muted-foreground">{stat.label}</span>
                </div>
              ))}
            </div>
          </div>

          <HeroInstrument query={t('chips.1')} locale={locale} />
        </div>

        <div className="mx-auto flex max-w-page flex-wrap items-center gap-2 px-6 pb-10">
          <span className="mr-1 text-label text-muted-foreground">{t('chips.label')}</span>
          {chips.map((chip, position) => (
            <a
              key={chip.label}
              href={chip.href}
              className={`${position >= 4 ? 'hidden md:inline-flex' : 'inline-flex'} items-center rounded-full border border-border px-3 py-2 text-label text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring`}
            >
              {chip.label}
            </a>
          ))}
        </div>
      </section>
    </>
  );
}
