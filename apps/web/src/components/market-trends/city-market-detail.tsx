'use client';

import { useLocale, useTranslations } from 'next-intl';
import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { resolveLocale } from '@/lib/format';
import { cn } from '@/lib/utils';
import { currencyUnit, type CityMarketSummary } from './city-market-stats';

/**
 * The city in detail.
 *
 * The panel says what one city is worth: how many listings the catalogue
 * holds for it, where its prices sit between the cheapest and the dearest,
 * and where its average falls on that line. The bar is drawn on one scale
 * for the whole catalogue, so two cities can be read against each other.
 *
 * A city the catalogue holds nothing for says so, and points at the place
 * where the missing half is configured - a data provider with a key.
 */

function number(value: number, locale: string): string {
  try {
    return new Intl.NumberFormat(resolveLocale(locale), {
      maximumFractionDigits: 0,
    }).format(value);
  } catch {
    return String(value);
  }
}

export interface CityMarketDetailProps {
  /** The city the panel is about. */
  city: CityMarketSummary | null;
  /** The price the whole catalogue tops out at - the scale of the bar. */
  scale: number;
  className?: string;
}

export function CityMarketDetail({ city, scale, className }: CityMarketDetailProps) {
  const t = useTranslations('pages.cityOverview');
  const locale = useLocale();

  if (!city) return null;

  const unit = currencyUnit(city.currency);
  // The bar and its marker are the sales only: the cheapest, the dearest and
  // the median sale. A rent never stands on the same line.
  const marker = city.medianPrice ?? city.avgPrice;
  const hasSales =
    city.split && city.listingCount > 0 && city.minPrice !== null && city.maxPrice !== null;

  const minLeft = hasSales ? ((city.minPrice as number) / scale) * 100 : 0;
  const barWidth = hasSales
    ? (((city.maxPrice as number) - (city.minPrice as number)) / scale) * 100
    : 0;
  const markerLeft = hasSales && marker !== null ? (marker / scale) * 100 : 0;

  const searchLink = (
    <div className="mt-4 flex flex-wrap items-center gap-2">
      <Button asChild size="sm" className="h-9">
        <Link href={`/${locale}/search?q=${encodeURIComponent(`properties in ${city.city}`)}`}>
          {t('detail.searchCta', { city: city.label })}
        </Link>
      </Button>
      <Button asChild size="sm" variant="outline" className="h-9">
        <Link href={`/${locale}/market-trends`}>{t('detail.trendsCta')}</Link>
      </Button>
    </div>
  );

  return (
    <Card className={cn('mx-6 mb-6 p-4', className)}>
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-lede font-semibold leading-6 text-foreground">{city.label}</span>
        <MonoAnnotation>{t('detail.listings', { count: city.listingCount })}</MonoAnnotation>
      </div>

      {city.listingCount === 0 ? (
        // A visitor cannot connect a data source here, so the panel does not
        // send them to the administration; it says how a deployment fills it.
        <p className="mt-3 text-app leading-5 text-muted-foreground">
          {t('detail.emptyNoAdmin', { city: city.label })}
        </p>
      ) : (
        <>
          {hasSales ? (
            <div className="mt-3 flex flex-col gap-1.5">
              <span className="text-annot leading-4 text-muted-foreground">
                {t('detail.priceRange', { unit })}
                {city.saleCount !== null
                  ? ` · ${t('detail.sample', { count: city.saleCount })}`
                  : ''}
              </span>
              <div className="relative h-7" data-testid="price-range">
                <div className="absolute left-0 right-0 top-3.25 h-0.5 bg-border" />
                <div
                  className="absolute top-2.5 h-2 rounded-sm bg-foreground"
                  style={{ left: `${minLeft}%`, width: `${barWidth}%` }}
                />
                <div
                  className="absolute top-1 h-5 w-0.5 bg-action"
                  style={{ left: `${markerLeft}%` }}
                  aria-hidden="true"
                />
              </div>
              <div className="flex items-baseline justify-between gap-3 font-mono text-annot leading-4">
                <span className="text-foreground">{number(city.minPrice as number, locale)}</span>
                {marker !== null ? (
                  <span className="text-action">
                    {t('detail.median', { value: number(marker, locale) })}
                  </span>
                ) : null}
                <span className="text-foreground">{number(city.maxPrice as number, locale)}</span>
              </div>
            </div>
          ) : city.split ? (
            <p className="mt-3 text-app leading-5 text-muted-foreground">
              {t('detail.noSales', { city: city.label })}
            </p>
          ) : (
            <p className="mt-3 text-app leading-5 text-muted-foreground">{t('ledger.pending')}</p>
          )}

          {city.split && city.rentMedian !== null ? (
            <p className="mt-2 font-mono text-annot leading-4 text-muted-foreground">
              {t('detail.rentMedian', { value: number(city.rentMedian, locale) })}
            </p>
          ) : null}
          {city.periodFrom && city.periodTo ? (
            <p className="mt-1 font-mono text-annot leading-4 text-muted-foreground">
              {t('detail.period', { from: city.periodFrom, to: city.periodTo })}
            </p>
          ) : null}

          {searchLink}
        </>
      )}
    </Card>
  );
}
