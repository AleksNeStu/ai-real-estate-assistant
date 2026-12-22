import Link from 'next/link';
import { getTranslations } from 'next-intl/server';

import { Section } from '@/components/landing/section';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { fetchServerOfficialPrices } from '@/lib/api/server';
import { formatPrice, resolveLocale } from '@/lib/format';

/** The cities the landing prints under the first one. */
const LISTED = 5;

/**
 * The official price, with its evidence.
 *
 * The one thing on the page a neighbouring portal does not print: what a
 * square metre sold for, how many notarial sales that is measured on and over
 * which period. The numbers are read from the register on the server. A
 * deployment without the register, or a register that is still measuring,
 * has no such section - a price is never filled in.
 */
export async function PriceEvidence({ locale }: { locale: string }) {
  const figures = await fetchServerOfficialPrices();
  if (!figures) return null;

  const t = await getTranslations('landing.evidence');
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 0 });
  const perSqm = (value: number | null, currency: string) =>
    value === null ? '—' : formatPrice(Math.round(value), currency, locale);
  const [first, ...rest] = figures;

  return (
    <Section id="evidence" data-testid="price-evidence">
      <div className="grid grid-cols-1 gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:gap-14">
        <div className="flex flex-col gap-5">
          <h2 className="text-section font-semibold">{t('title')}</h2>
          <p className="max-w-measure text-muted-foreground">{t('body')}</p>
          <div className="mt-2 border-t border-foreground pt-5">
            <p className="m-0 text-label text-muted-foreground">
              {t('medianIn', { place: first.place })}
            </p>
            <p className="m-0 font-mono text-section font-semibold tracking-tight lg:text-hero">
              {perSqm(first.median_price_per_sqm, first.currency)}
              <span className="text-h3 font-medium text-muted-foreground">/m²</span>
            </p>
            <p className="m-0 mt-2 max-w-measure font-mono text-annot text-muted-foreground">
              {t('basis', {
                count: number.format(first.sample_size),
                start: first.period_start ?? '',
                end: first.period_end ?? '',
              })}
            </p>
          </div>
        </div>

        <div className="flex flex-col gap-3 lg:pt-3">
          <div className="border-t border-foreground">
            {rest.slice(0, LISTED).map((place) => (
              <Link
                key={place.slug}
                href={`/${locale}/valuation/${place.slug}`}
                className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4 gap-y-0.5 border-b border-border py-3.5 transition-colors hover:bg-muted/50"
              >
                <span className="font-semibold">{place.place}</span>
                <span className="font-mono text-body font-semibold">
                  {perSqm(place.median_price_per_sqm, place.currency)}/m²
                </span>
                <span className="col-span-2 font-mono text-annot text-muted-foreground">
                  {perSqm(place.first_quartile_price_per_sqm, place.currency)} –{' '}
                  {perSqm(place.third_quartile_price_per_sqm, place.currency)} ·{' '}
                  {t('sales', { count: number.format(place.sample_size) })}
                </span>
              </Link>
            ))}
          </div>
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <Link
              href={`/${locale}/valuation`}
              className="inline-flex min-h-10 items-center text-app font-medium text-foreground underline-offset-4 hover:underline"
            >
              {t('link')} →
            </Link>
            <MonoAnnotation>{t('source')}</MonoAnnotation>
          </div>
        </div>
      </div>
    </Section>
  );
}
