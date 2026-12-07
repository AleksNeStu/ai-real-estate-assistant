'use client';

import { useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { useTranslations } from 'next-intl';

import { getCatalogueStats } from '@/lib/api/search';
import type { CatalogueStats } from '@/lib/types';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states';
import { CityMarketLedger } from '@/components/market-trends/city-market-ledger';
import { CityMarketDetail } from '@/components/market-trends/city-market-detail';
import {
  CITY_CATALOGUE,
  priceScale,
  summariseFromStats,
} from '@/components/market-trends/city-market-stats';

const CityMarketMap = dynamic(() => import('@/components/market-trends/city-market-map'), {
  ssr: false,
  loading: () => <div className="h-full w-full animate-pulse bg-muted/40" />,
});

/**
 * The market of a city, city by city.
 *
 * The route reads the catalogue's own statistics once: how many listings
 * each city holds and - from a server that reports them apart - the sale
 * medians and the rent median. It used to run ten searches of a hundred
 * rows and average what came back, sales and rents together. A city the
 * catalogue holds nothing for is drawn as a row with dashes, not hidden.
 */
export default function CityOverviewPage() {
  const t = useTranslations('pages.cityOverview');
  const tCommon = useTranslations('common');

  const [loading, setLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const [stats, setStats] = useState<CatalogueStats | null>(null);
  const [selectedCity, setSelectedCity] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setHasError(false);
      try {
        const data = await getCatalogueStats();
        if (cancelled) return;
        setStats(data);
        const summaries = summariseFromStats(data);
        // The first city the catalogue actually holds is the one that opens.
        const firstCovered = summaries.find((city) => city.listingCount > 0);
        setSelectedCity(firstCovered?.city ?? CITY_CATALOGUE[0].name);
        setHasError(!firstCovered);
      } catch {
        if (!cancelled) setHasError(true);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  const cities = useMemo(() => summariseFromStats(stats), [stats]);
  const scale = useMemo(() => priceScale(cities), [cities]);
  const selected = useMemo(
    () => cities.find((city) => city.city === selectedCity) ?? null,
    [cities, selectedCity]
  );

  const listingTotal = useMemo(
    () => cities.reduce((total, city) => total + city.listingCount, 0),
    [cities]
  );
  const covered = useMemo(() => cities.filter((city) => city.listingCount > 0).length, [cities]);

  return (
    <div
      className="mx-auto flex min-h-[calc(100vh-var(--topbar-h))] w-full max-w-page flex-col"
      aria-live="polite"
    >
      <div className="border-b border-border px-6 pb-5 pt-6">
        <PageHeader
          title={t('title')}
          description={t('description')}
          actions={
            <MonoAnnotation>
              {t('source', {
                listings: listingTotal,
                covered,
                total: CITY_CATALOGUE.length,
              })}
            </MonoAnnotation>
          }
        />
      </div>

      {loading ? (
        <div className="px-6 py-8">
          <LoadingState rows={8} />
        </div>
      ) : hasError && listingTotal === 0 ? (
        <div className="px-6 py-8">
          <ErrorState
            title={t('empty.title')}
            description={t('errors.noData')}
            onRetry={() => setAttempt((value) => value + 1)}
            retryLabel={tCommon('retry')}
          />
        </div>
      ) : (
        <div className="grid flex-1 grid-cols-1 lg:grid-cols-[600px_minmax(0,1fr)]">
          <div className="flex flex-col border-b border-border lg:border-b-0 lg:border-r">
            <CityMarketLedger cities={cities} selected={selectedCity} onSelect={setSelectedCity} />
            <CityMarketDetail city={selected} scale={scale} />
          </div>

          <div className="relative min-h-130 lg:min-h-180">
            {listingTotal > 0 ? (
              <CityMarketMap cities={cities} selected={selectedCity} onSelect={setSelectedCity} />
            ) : (
              <EmptyState
                title={t('empty.title')}
                description={t('errors.noData')}
                className="px-6"
              />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
