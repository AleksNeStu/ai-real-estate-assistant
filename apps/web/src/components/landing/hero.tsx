import { getTranslations } from 'next-intl/server';

import { AddressForm } from '@/components/landing/address-form';
import { Walkthrough } from '@/components/landing/walkthrough/walkthrough';
import { resolveLocale } from '@/lib/format';
import { metrics } from '@/lib/metrics';
import { LANDING_SLOTS, withSlot } from '@/lib/utm';

/**
 * The hero of the landing.
 *
 * The first screen answers three questions and no more: what this is, who it
 * is for, and what the button does. It is for an estate agency that has to
 * defend a price to a seller, so the promise is a price analysis the seller can
 * check, and the one action is an address. Under them the walkthrough shows the
 * product's own interface. The search is a quiet link; the plans, the studio
 * and the repository live further down.
 *
 * The figures beside the promise are the measured accuracy, the poor half of it
 * included. They belong to the full analysis of the workspace: the page the
 * button opens works out a plainer number, and the line under the form says so.
 */
export async function Hero({ locale }: { locale: string }) {
  const t = await getTranslations('landing.hero');

  const { accuracy } = metrics;
  const number = new Intl.NumberFormat(resolveLocale(locale), { useGrouping: 'always' });
  const percent = new Intl.NumberFormat(resolveLocale(locale), {
    style: 'percent',
    minimumFractionDigits: 1,
  });
  const figures = [
    { value: percent.format(accuracy.median_error), label: t('accuracyError') },
    { value: number.format(accuracy.tested), label: t('accuracySales') },
    { value: number.format(accuracy.counties), label: t('accuracyCounties') },
  ];

  const quiet =
    'inline-flex min-h-10 items-center text-app font-medium text-foreground underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-ring';

  return (
    <section className="hero-ground border-b border-border">
      <div className="mx-auto flex max-w-page flex-col gap-12 px-6 pb-20 pt-16 lg:pt-20">
        <div className="grid grid-cols-1 items-end gap-10 lg:grid-cols-[minmax(0,1fr)_300px]">
          <div className="flex flex-col gap-6">
            <h1 className="max-w-4xl text-section font-semibold lg:text-hero">{t('title')}</h1>
            <p className="max-w-2xl text-lede text-muted-foreground">{t('body')}</p>
            {/* The one teal action of the first view. */}
            <AddressForm locale={locale} slot={LANDING_SLOTS.heroPrice} asTool />
            <div className="flex max-w-2xl flex-col gap-1 text-label text-muted-foreground">
              <p className="m-0">{t('quick')}</p>
              <p className="m-0">
                {t('limit', {
                  silent: accuracy.counties_without_town,
                  counties: accuracy.register_counties,
                })}
              </p>
              <a
                href={withSlot(`/${locale}/search`, LANDING_SLOTS.heroSearch)}
                className={`${quiet} self-start`}
              >
                {t('searchLink')} →
              </a>
            </div>
          </div>

          <div className="flex flex-col gap-3" data-testid="accuracy">
            <h2 className="m-0 text-app font-semibold">{t('accuracyTitle')}</h2>
            <dl className="m-0 border-t border-border">
              {figures.map((figure) => (
                <div
                  key={figure.label}
                  className="flex flex-row-reverse items-baseline justify-end gap-3 border-b border-border py-3"
                >
                  <dt className="text-annot text-muted-foreground">{figure.label}</dt>
                  <dd className="m-0 w-20 shrink-0 font-mono text-h3 font-semibold">
                    {figure.value}
                  </dd>
                </div>
              ))}
            </dl>
            <a
              href={`${withSlot(`/${locale}/metrics`, LANDING_SLOTS.heroAccuracy)}#accuracy`}
              className={`${quiet} self-start`}
            >
              {t('accuracyHow')} →
            </a>
          </div>
        </div>

        <Walkthrough locale={locale} />
      </div>
    </section>
  );
}
