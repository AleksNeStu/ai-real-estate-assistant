import Link from 'next/link';
import { getTranslations } from 'next-intl/server';

import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PAGE_SECTION } from '@/components/ui/page-shell';
import { fetchServerPlaceCatalogue, fetchServerPlaceFigures } from '@/lib/api/server';
import type { PlaceFigures } from '@/lib/api/places';
import { formatPrice, resolveLocale } from '@/lib/format';
import { cn } from '@/lib/utils';

/** How many cities the table reads: the register covers a handful of them. */
const MAX_PLACES = 12;

/**
 * What a square metre costs, city by city, from the official register.
 *
 * Every row carries its evidence: how many registered sales the median rests
 * on and the period they cover. A city the register holds nothing for has no
 * row, and a deployment without the register has no table - an empty one
 * would read as "worth nothing".
 */
export async function OfficialPrices({ locale }: { locale: string }) {
  const catalogue = await fetchServerPlaceCatalogue();
  const places = (catalogue?.places ?? []).slice(0, MAX_PLACES);
  const figures = (await Promise.all(places.map((place) => fetchServerPlaceFigures(place.slug))))
    .filter((entry): entry is PlaceFigures => typeof entry?.median_price_per_sqm === 'number')
    .sort((a, b) => (b.median_price_per_sqm ?? 0) - (a.median_price_per_sqm ?? 0));
  if (!figures.length) return null;

  const t = await getTranslations({ locale, namespace: 'pages.valuation' });
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 0 });
  const perSqm = (value: number | null, currency: string) =>
    value === null ? '—' : formatPrice(Math.round(value), currency, locale);
  const columns = 'md:grid-cols-[1.2fr_1fr_1.5fr_.8fr_1.4fr]';

  return (
    <section
      aria-labelledby="official-prices"
      data-testid="official-prices"
      className={PAGE_SECTION}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="official-prices" className="text-title font-semibold">
          {t('official.title')}
        </h2>
        <MonoAnnotation>{t('registerSource')}</MonoAnnotation>
      </div>
      <p className="mt-2 max-w-measure text-body text-muted-foreground">{t('official.lede')}</p>

      <div role="table" aria-labelledby="official-prices" className="mt-6 border-t border-foreground">
        <div
          role="row"
          className={cn('hidden gap-4 border-b border-border py-2 text-annot text-muted-foreground md:grid', columns)}
        >
          <span role="columnheader">{t('official.city')}</span>
          <span role="columnheader" className="text-right">{t('official.median')}</span>
          <span role="columnheader" className="text-right">{t('official.middleHalf')}</span>
          <span role="columnheader" className="text-right">{t('official.sales')}</span>
          <span role="columnheader" className="text-right">{t('official.period')}</span>
        </div>
        {figures.map((place) => (
          <div
            key={place.slug}
            role="row"
            className={cn('grid grid-cols-2 items-baseline gap-x-4 gap-y-1 border-b border-border py-3 md:grid', columns)}
          >
            <span role="cell">
              <Link
                href={`/${locale}/valuation/${place.slug}`}
                className="text-body font-medium text-foreground underline-offset-4 hover:underline"
              >
                {place.place}
              </Link>
            </span>
            <span role="cell" className="text-right font-mono text-body font-semibold">
              {perSqm(place.median_price_per_sqm, place.currency)}
            </span>
            <span role="cell" className="font-mono text-annot text-muted-foreground md:text-right">
              {perSqm(place.first_quartile_price_per_sqm, place.currency)} –{' '}
              {perSqm(place.third_quartile_price_per_sqm, place.currency)}
            </span>
            <span role="cell" className="text-right font-mono text-annot text-muted-foreground">
              {number.format(place.sample_size)}
            </span>
            <span role="cell" className="col-span-2 font-mono text-annot text-muted-foreground md:col-span-1 md:text-right">
              {place.period_start} – {place.period_end}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
