'use client';

import { RotateCcw } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { hasPage } from '@/lib/distribution';
import { resolveLocale } from '@/lib/format';
import { cn } from '@/lib/utils';
import { PriceRangeSlider } from './price-range-slider';
import { cityLabel, currencyUnit, type CityMarketSummary } from './city-market-stats';

/**
 * The city in detail.
 *
 * The panel says what one city is worth: how many listings the catalogue
 * holds for it, where its prices sit between the cheapest and the dearest,
 * and where its median falls on that line. The price-range bar is a real
 * two-thumb control when the city's sale listings are loaded: dragging or
 * arrow-keying a thumb filters those listings, and the count, the median,
 * the map pins and the "Search <city>" link follow the chosen range.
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

/** The loaded sale listings and the chosen range for the price control. */
export interface CitySaleFilter {
  loading: boolean;
  /** The cheapest and dearest sale in the city; null when none are loaded. */
  bounds: [number, number] | null;
  /** The chosen range, or null while it spans the whole city. */
  range: [number, number] | null;
  totalCount: number;
  filteredCount: number;
  filteredMedian: number | null;
  onChange: (range: [number, number]) => void;
  onReset: () => void;
}

export interface CityMarketDetailProps {
  /** The city the panel is about. */
  city: CityMarketSummary | null;
  /** The price the whole catalogue tops out at - the scale of the bar. */
  scale: number;
  /** The interactive range control backed by the city's sale listings. */
  saleFilter?: CitySaleFilter | null;
  className?: string;
}

export function CityMarketDetail({ city, scale, saleFilter, className }: CityMarketDetailProps) {
  const t = useTranslations('pages.cityOverview');
  const locale = useLocale();

  if (!city) return null;

  const label = cityLabel(city.label, locale);
  const unit = currencyUnit(city.currency);
  const format = (value: number) => `${number(value, locale)} ${unit}`;
  // The bar and its marker are the sales only: the cheapest, the dearest and
  // the median sale. A rent never stands on the same line.
  const hasSales =
    city.split && city.listingCount > 0 && city.minPrice !== null && city.maxPrice !== null;
  const hasNoSales = city.split && city.saleCount === 0;

  const activeRange =
    saleFilter && saleFilter.bounds && saleFilter.range
      ? saleFilter.range
      : saleFilter && saleFilter.bounds
        ? saleFilter.bounds
        : null;
  const isFiltered = Boolean(
    saleFilter &&
    saleFilter.bounds &&
    saleFilter.range &&
    (saleFilter.range[0] > saleFilter.bounds[0] || saleFilter.range[1] < saleFilter.bounds[1])
  );
  const interactiveSlider = Boolean(
    saleFilter &&
    !saleFilter.loading &&
    saleFilter.bounds &&
    saleFilter.bounds[1] > saleFilter.bounds[0] &&
    activeRange
  );

  const shownMin = activeRange ? activeRange[0] : city.minPrice;
  const shownMax = activeRange ? activeRange[1] : city.maxPrice;
  const shownMedian = activeRange
    ? (saleFilter?.filteredMedian ?? city.medianPrice)
    : (city.medianPrice ?? city.avgPrice);
  const marker = shownMedian ?? null;

  const minLeft = hasSales ? ((shownMin as number) / scale) * 100 : 0;
  const barWidth = hasSales ? (((shownMax as number) - (shownMin as number)) / scale) * 100 : 0;
  const markerLeft = hasSales && marker !== null ? (marker / scale) * 100 : 0;

  let searchHref = `/${locale}/search?q=${encodeURIComponent(`properties in ${city.city}`)}`;
  if (isFiltered && activeRange) {
    searchHref += `&min_price=${Math.round(activeRange[0])}&max_price=${Math.round(activeRange[1])}`;
  }

  const searchLink = (
    <div className="mt-4 flex flex-wrap items-center gap-2">
      <Button asChild size="sm" className="h-9">
        <Link href={searchHref} data-testid="city-search-cta">
          {t('detail.searchCta', { city: label })}
        </Link>
      </Button>
      {hasPage('/market-trends') && (
        <Button asChild size="sm" variant="outline" className="h-9">
          <Link href={`/${locale}/market-trends`}>{t('detail.trendsCta')}</Link>
        </Button>
      )}
    </div>
  );

  return (
    <Card className={cn('mx-6 mb-6 p-4', className)}>
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-lede font-semibold leading-6 text-foreground">{label}</span>
        <MonoAnnotation>{t('detail.listings', { count: city.listingCount })}</MonoAnnotation>
      </div>

      {city.listingCount === 0 ? (
        // A visitor cannot connect a data source here, so the panel does not
        // send them to the administration; it says how a deployment fills it.
        <p className="mt-3 text-app leading-5 text-muted-foreground">
          {t('detail.emptyNoAdmin', { city: label })}
        </p>
      ) : (
        <>
          {hasSales ? (
            <div className="mt-3 flex flex-col gap-1.5">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-annot leading-4 text-muted-foreground">
                  {t('detail.priceRange', { unit })}
                  {saleFilter && !saleFilter.loading && saleFilter.bounds
                    ? ` · ${t('detail.sample', { count: saleFilter.filteredCount })}`
                    : city.saleCount !== null
                      ? ` · ${t('detail.sample', { count: city.saleCount })}`
                      : ''}
                </span>
                {isFiltered ? (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => saleFilter?.onReset()}
                    className="h-6 px-2 text-annot"
                    data-testid="price-range-reset"
                  >
                    <RotateCcw className="mr-1 size-3" aria-hidden="true" />
                    {t('detail.resetRange')}
                  </Button>
                ) : null}
              </div>

              {saleFilter?.loading ? (
                <div
                  className="h-7 animate-pulse rounded bg-muted"
                  data-testid="price-range-loading"
                  aria-hidden="true"
                />
              ) : interactiveSlider && saleFilter && saleFilter.bounds && activeRange ? (
                <PriceRangeSlider
                  min={saleFilter.bounds[0]}
                  max={saleFilter.bounds[1]}
                  value={activeRange}
                  onChange={saleFilter.onChange}
                  formatValue={format}
                  minLabel={t('detail.rangeMin')}
                  maxLabel={t('detail.rangeMax')}
                  marker={marker}
                  testId="price-range"
                />
              ) : hasSales ? (
                // No listing list (a server without the endpoint) or a single
                // sale with no range to drag: a plain bar, never a thumb that
                // cannot move.
                <div className="relative h-7" data-testid="price-range" aria-hidden="true">
                  <div className="absolute left-0 right-0 top-3.25 h-0.5 bg-border" />
                  <div
                    className="absolute top-2.5 h-2 rounded-sm bg-foreground"
                    style={{ left: `${minLeft}%`, width: `${barWidth}%` }}
                  />
                  <div
                    className="absolute top-1 h-5 w-0.5 bg-action"
                    style={{ left: `${markerLeft}%` }}
                  />
                </div>
              ) : null}

              {!saleFilter?.loading && saleFilter?.bounds && saleFilter.filteredCount === 0 ? (
                <p className="text-annot leading-4 text-muted-foreground" role="status">
                  {t('detail.noSalesInRange')}
                </p>
              ) : null}

              <div className="flex items-baseline justify-between gap-3 font-mono text-annot leading-4">
                <span className="text-foreground" data-testid="price-range-min-value">
                  {number(shownMin as number, locale)}
                </span>
                {marker !== null ? (
                  <span className="text-action" data-testid="price-range-median">
                    {t('detail.median', { value: number(marker, locale) })}
                  </span>
                ) : null}
                <span className="text-foreground" data-testid="price-range-max-value">
                  {number(shownMax as number, locale)}
                </span>
              </div>
            </div>
          ) : hasNoSales ? (
            <p className="mt-3 text-app leading-5 text-muted-foreground">
              {t('detail.noSales', { city: label })}
            </p>
          ) : city.split && saleFilter && !saleFilter.loading && saleFilter.totalCount === 0 ? (
            <p className="mt-3 text-app leading-5 text-muted-foreground">
              {t('detail.noSales', { city: label })}
            </p>
          ) : city.split ? (
            <p className="mt-3 text-app leading-5 text-muted-foreground">
              {t('detail.noSales', { city: label })}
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
