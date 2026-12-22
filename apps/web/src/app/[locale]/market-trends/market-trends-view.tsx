'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import { Loader2 } from 'lucide-react';

import { getMarketTrends, getMarketIndicators, type MarketListingType } from '@/lib/api';
import { userErrorMessage } from '@/lib/api/error-message';
import { MarketTrends, MarketIndicators, MarketTrendPoint } from '@/lib/types';
import { AreaComparisonComponent } from '@/components/analytics/area-comparison';
import { PageHeader } from '@/components/ui/page-header';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { MarketIndicatorsPanel } from '@/components/market-trends/market-indicators';
import { DistrictsLedger } from '@/components/market-trends/districts-ledger';
import { PAGE_BAND, pageShellClass } from '@/components/ui/page-shell';

// Recharts is a 5+ MB bundle; dynamic-import with ssr: false so it only
// ships to the browser after the page has rendered. Both charts live in the
// lazy component below, and the frame around each of them holds the space
// open, so the page does not move when the bundle arrives.
const MarketTrendsChartsLazy = dynamic(
  () => import('@/components/market-trends/MarketTrendsCharts').then((m) => m.MarketTrendsCharts),
  {
    ssr: false,
    loading: () => <div className="h-64 w-full animate-pulse rounded-lg bg-muted" />,
  }
);

const CONTROL_CLASS =
  'h-9 w-full rounded-md border border-input bg-background px-2.5 text-label text-foreground';
const LABEL_CLASS = 'text-annot font-medium text-foreground';

const MARKETS: MarketListingType[] = ['sale', 'rent'];

/** The market the address names: `?market=rent` shares a view of the rents. */
function marketFromUrl(): MarketListingType {
  if (typeof window === 'undefined') return 'sale';
  return new URLSearchParams(window.location.search).get('market') === 'rent' ? 'rent' : 'sale';
}

/** Write the market into the address without a navigation; sale is the default. */
function writeMarketToUrl(market: MarketListingType): void {
  const url = new URL(window.location.href);
  if (market === 'rent') url.searchParams.set('market', 'rent');
  else url.searchParams.delete('market');
  window.history.replaceState(window.history.state, '', url);
}

export default function MarketTrendsView({
  initialTrends = null,
  initialIndicators = null,
}: {
  /** The default view (a year of sales) as the server read it. */
  initialTrends?: MarketTrends | null;
  initialIndicators?: MarketIndicators | null;
}) {
  const t = useTranslations('pages.marketTrends');
  // "Apply Filters" and the listing counter are shared copy — they live in
  // the `search` and `cma` namespaces of the catalogue, so they are read from
  // there instead of being written out again here.
  const tSearch = useTranslations('search');
  const tError = useTranslations('error');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [trends, setTrends] = useState<MarketTrends | null>(initialTrends);
  const [indicators, setIndicators] = useState<MarketIndicators | null>(initialIndicators);

  // Filter state
  const [city, setCity] = useState<string>('');
  const [interval, setInterval] = useState<'month' | 'quarter' | 'year'>('month');
  const [monthsBack, setMonthsBack] = useState<number>(12);
  // Sales and rents are two markets: a rent is a monthly figure and is never
  // averaged with a sale price.
  const [market, setMarket] = useState<MarketListingType>('sale');

  // The two requests are independent: a failure of the indicators must not
  // cost the visitor the curve, and the other way round.
  const fetchData = useCallback(async () => {
    setLoading(true);
    setError(null);

    const [trendsResult, indicatorsResult] = await Promise.allSettled([
      getMarketTrends({
        city: city || undefined,
        interval,
        months_back: monthsBack,
        listing_type: market,
      }),
      getMarketIndicators(city || undefined, market),
    ]);

    if (trendsResult.status === 'fulfilled') setTrends(trendsResult.value);
    if (indicatorsResult.status === 'fulfilled') setIndicators(indicatorsResult.value);

    const failure =
      trendsResult.status === 'rejected'
        ? trendsResult.reason
        : indicatorsResult.status === 'rejected'
          ? indicatorsResult.reason
          : null;
    // A 404 means the city is not in the catalogue - said as such, not as a failure.
    const notFound =
      failure && typeof failure === 'object' && (failure as { status?: unknown }).status === 404;
    setError(
      failure
        ? notFound
          ? t('notInCatalogue', { city: city || '—' })
          : userErrorMessage(failure, tError)
        : null
    );
    setLoading(false);
  }, [city, interval, monthsBack, market, t, tError]);

  // The first load runs at once, on the market the address names; a change
  // of market refetches at once as well. The interval and the months refetch
  // when the typing stops, and the city waits for "Apply" so each keystroke
  // is not a request.
  const loadedMarket = useRef<MarketListingType | null>(null);
  useEffect(() => {
    if (loadedMarket.current === null) {
      loadedMarket.current = market;
      const fromUrl = marketFromUrl();
      if (fromUrl !== market) {
        setMarket(fromUrl);
        return;
      }
      // The server already sent this view.
      if (initialTrends && initialIndicators) return;
      void fetchData();
      return;
    }
    if (loadedMarket.current !== market) {
      loadedMarket.current = market;
      void fetchData();
      return;
    }
    const timer = window.setTimeout(() => {
      void fetchData();
    }, 400);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- quality-gate-allow: the city waits for "Apply", so it must not refetch here
  }, [interval, monthsBack, market]);

  const chooseMarket = (next: MarketListingType) => {
    if (next === market) return;
    setMarket(next);
    writeMarketToUrl(next);
  };

  const chartData = useMemo(
    () =>
      trends?.data_points.map((point: MarketTrendPoint) => ({
        period: point.period,
        avgPrice: point.average_price,
        medianPrice: point.median_price,
        volume: point.volume,
        currency: point.currency,
      })) || [],
    [trends]
  );

  // The currency the prices of this market are in. It is what the districts
  // are quoted in as well - they come from the same catalogue.
  const currency = useMemo(() => chartData.find((point) => point.currency)?.currency, [chartData]);

  // The price per m² of the last period - the one number of the curve that
  // belongs on the indicators panel.
  const pricePerSqm = useMemo(() => {
    const last = trends?.data_points[trends.data_points.length - 1];
    return last?.avg_price_per_sqm ?? null;
  }, [trends]);

  // Every number on the page belongs to one market, so the scope line and
  // the chart caption name it.
  const marketLabel = market === 'rent' ? t('filters.rentCaption') : t('filters.sale');
  const scope = `${marketLabel} · ${t('scope', {
    city: city || t('scopeAllCities'),
    months: monthsBack,
  })}`;
  const chartCaption = `${marketLabel} · ${t('chartCaption', {
    months: monthsBack,
    interval: t(
      `filters.${interval === 'month' ? 'monthly' : interval === 'quarter' ? 'quarterly' : 'yearly'}`
    ),
  })}`;

  return (
    <div
      className={pageShellClass('page')}
      aria-live="polite"
    >
      <div className={PAGE_BAND}>
        <PageHeader
          title={t('title')}
          description={t('description')}
          actions={<MonoAnnotation>{scope}</MonoAnnotation>}
        />

        {/* Filters */}
        <div className="mt-5 grid items-end gap-3 sm:grid-cols-[auto_minmax(0,1fr)_160px_120px_auto]">
          <div className="space-y-1.5">
            <span id="market-label" className={`block ${LABEL_CLASS}`}>
              {t('filters.market')}
            </span>
            <div
              role="group"
              aria-labelledby="market-label"
              className="inline-flex h-9 rounded-md border border-input bg-background p-0.5"
            >
              {MARKETS.map((option) => (
                <button
                  key={option}
                  type="button"
                  aria-pressed={market === option}
                  data-testid={`market-${option}`}
                  onClick={() => chooseMarket(option)}
                  className={[
                    'rounded-sm px-3 text-label transition-colors focus-visible:outline-2 focus-visible:outline-ring',
                    market === option
                      ? 'bg-muted font-medium text-foreground'
                      : 'text-muted-foreground hover:text-foreground',
                  ].join(' ')}
                >
                  {t(`filters.${option}`)}
                </button>
              ))}
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="city" className={LABEL_CLASS}>
              {t('filters.city')}
            </Label>
            <Input
              id="city"
              className={CONTROL_CLASS}
              placeholder={t('filters.cityPlaceholder')}
              value={city}
              onChange={(e) => setCity(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="interval" className={LABEL_CLASS}>
              {t('filters.interval')}
            </Label>
            <Select value={interval} onValueChange={(v) => setInterval(v as typeof interval)}>
              <SelectTrigger id="interval" className={CONTROL_CLASS}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="month">{t('filters.monthly')}</SelectItem>
                <SelectItem value="quarter">{t('filters.quarterly')}</SelectItem>
                <SelectItem value="year">{t('filters.yearly')}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="months" className={LABEL_CLASS}>
              {t('filters.monthsBack')}
            </Label>
            <Input
              id="months"
              className={CONTROL_CLASS}
              type="number"
              min={1}
              max={60}
              value={monthsBack}
              onChange={(e) => {
                const value = parseInt(e.target.value, 10);
                setMonthsBack(Number.isFinite(value) ? Math.min(60, Math.max(1, value)) : 12);
              }}
            />
          </div>
          <div>
            <Button onClick={() => void fetchData()} disabled={loading} className="h-9">
              {loading && <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />}
              {tSearch('filters.applyFilters')}
            </Button>
          </div>
        </div>
      </div>

      {error ? (
        <div className="px-6 pt-6">
          <ErrorState
            title={t('errors.load')}
            description={error}
            onRetry={() => void fetchData()}
            retryLabel={tError('retry')}
          />
        </div>
      ) : null}

      {loading && !trends ? (
        <div className="px-6 py-6" role="status" aria-label={tCommon('loading')}>
          <LoadingState rows={4} />
        </div>
      ) : (
        <div className="grid flex-1 grid-cols-1 gap-6 p-6 lg:grid-cols-[minmax(0,1fr)_360px]">
          <div className="flex min-w-0 flex-col gap-6">
            {trends && trends.data_points.length > 0 ? (
              <MarketTrendsChartsLazy chartData={chartData} caption={chartCaption} />
            ) : trends && !error ? (
              <EmptyState title={t('empty.title')} description={t('empty.description')} />
            ) : null}

            <AreaComparisonComponent />
          </div>

          <aside className="flex min-w-0 flex-col gap-4">
            {indicators ? (
              <MarketIndicatorsPanel
                indicators={indicators}
                city={city || null}
                pricePerSqm={pricePerSqm}
              />
            ) : null}

            {indicators ? (
              <DistrictsLedger
                indicators={indicators}
                currency={currency}
                perMonth={market === 'rent'}
              />
            ) : null}

            <Link
              href={`/${locale}/cma`}
              className="flex items-center justify-between rounded-lg border border-border px-4 py-3 text-app font-medium text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring"
            >
              {t('aside.cmaCta')}
              <span aria-hidden="true">→</span>
            </Link>
            <Link
              href={`/${locale}/valuation`}
              className="flex items-center justify-between rounded-lg border border-border px-4 py-3 text-app font-medium text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring"
            >
              {t('aside.valuationCta')}
              <span aria-hidden="true">→</span>
            </Link>
          </aside>
        </div>
      )}
    </div>
  );
}
