'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { useTranslations } from 'next-intl';

import { getCatalogueStats, getCitySaleListings } from '@/lib/api/search';
import type { CatalogueCitySaleListing, CatalogueStats } from '@/lib/types';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states';
import { CityMarketLedger } from '@/components/market-trends/city-market-ledger';
import { CityMarketDetail } from '@/components/market-trends/city-market-detail';
import {
  CITY_CATALOGUE,
  median,
  priceScale,
  summariseFromStats,
} from '@/components/market-trends/city-market-stats';
import type { CitySalePoint } from '@/components/market-trends/city-market-map-shared';
import { PAGE_BAND, pageShellClass } from '@/components/ui/page-shell';

const CityMarketMap = dynamic(() => import('@/components/market-trends/city-market-map'), {
  ssr: false,
  loading: () => <div className="h-full min-h-130 w-full animate-pulse bg-muted/40 lg:min-h-180" />,
});

/** The first city the catalogue actually holds is the one that opens. */
function openingCity(stats: CatalogueStats): string {
  return (
    summariseFromStats(stats).find((city) => city.listingCount > 0)?.city ?? CITY_CATALOGUE[0].name
  );
}

/**
 * The market of a city, city by city.
 *
 * The route reads the catalogue's own statistics once: how many listings
 * each city holds and - from a server that reports them apart - the sale
 * medians and the rent median. The selected city's sale listings are then
 * loaded for the price-range control, which filters the count, the median,
 * the map pins and the search link together.
 */
export default function CityOverviewView({
  initialStats = null,
}: {
  /** The catalogue as the server read it; without it the browser asks. */
  initialStats?: CatalogueStats | null;
}) {
  const t = useTranslations('pages.cityOverview');
  const tCommon = useTranslations('common');

  const [loading, setLoading] = useState(!initialStats);
  const [hasError, setHasError] = useState(false);
  const [stats, setStats] = useState<CatalogueStats | null>(initialStats);
  const [selectedCity, setSelectedCity] = useState<string | null>(() =>
    initialStats ? openingCity(initialStats) : null
  );
  const [attempt, setAttempt] = useState(0);

  const [saleListings, setSaleListings] = useState<CatalogueCitySaleListing[]>([]);
  const [saleLoading, setSaleLoading] = useState(false);
  const [saleRange, setSaleRange] = useState<[number, number] | null>(null);

  useEffect(() => {
    if (initialStats && attempt === 0) return;
    let cancelled = false;
    (async () => {
      setLoading(true);
      setHasError(false);
      try {
        const data = await getCatalogueStats();
        if (cancelled) return;
        setStats(data);
        setSelectedCity(openingCity(data));
        setHasError(!data.total);
      } catch {
        if (!cancelled) setHasError(true);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [attempt, initialStats]);

  const cities = useMemo(() => summariseFromStats(stats), [stats]);
  const scale = useMemo(() => priceScale(cities), [cities]);
  const selected = useMemo(
    () => cities.find((city) => city.city === selectedCity) ?? null,
    [cities, selectedCity]
  );

  const catalogueCity = selected?.catalogueName ?? selected?.city ?? null;
  const selectedHasSales = Boolean(
    selected && selected.split && selected.listingCount > 0 && (selected.saleCount ?? 0) > 0
  );

  // The selected city's sale listings, for the price-range control. A city
  // with no sales has nothing to filter, so it is not requested.
  useEffect(() => {
    setSaleRange(null);
    if (!catalogueCity || !selectedHasSales) {
      setSaleListings([]);
      setSaleLoading(false);
      return;
    }
    let cancelled = false;
    setSaleLoading(true);
    (async () => {
      try {
        const data = await getCitySaleListings(catalogueCity);
        if (!cancelled) setSaleListings(data.listings ?? []);
      } catch {
        if (!cancelled) setSaleListings([]);
      } finally {
        if (!cancelled) setSaleLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [catalogueCity, selectedHasSales]);

  const saleBounds = useMemo<[number, number] | null>(() => {
    const prices = saleListings
      .map((listing) => listing.price)
      .filter((price): price is number => typeof price === 'number' && Number.isFinite(price));
    if (!prices.length) return null;
    return [Math.min(...prices), Math.max(...prices)];
  }, [saleListings]);

  // Clamp the chosen range to the loaded bounds: switching from a wide city
  // to a narrow one must not leave the thumbs outside the new track.
  const effectiveRange = useMemo<[number, number] | null>(() => {
    if (!saleBounds) return null;
    if (!saleRange) return saleBounds;
    return [
      Math.max(saleBounds[0], Math.min(saleBounds[1], saleRange[0])),
      Math.max(saleBounds[0], Math.min(saleBounds[1], saleRange[1])),
    ];
  }, [saleBounds, saleRange]);

  const filteredSales = useMemo(() => {
    if (!effectiveRange) return saleListings;
    return saleListings.filter(
      (listing) =>
        listing.price >= effectiveRange[0] && listing.price <= effectiveRange[1]
    );
  }, [saleListings, effectiveRange]);

  const filteredMedian = useMemo(
    () => median(filteredSales.map((listing) => listing.price)),
    [filteredSales]
  );

  const salePoints = useMemo<CitySalePoint[]>(
    () =>
      selected && selectedHasSales
        ? filteredSales
            .filter(
              (listing) =>
                typeof listing.lat === 'number' &&
                typeof listing.lon === 'number' &&
                Number.isFinite(listing.lat) &&
                Number.isFinite(listing.lon)
            )
            .map((listing) => ({
              id: listing.id,
              lat: listing.lat as number,
              lon: listing.lon as number,
              price: listing.price,
              currency: listing.currency ?? selected.currency,
              title: listing.title,
            }))
        : [],
    [filteredSales, selected, selectedHasSales]
  );

  const handleSelectCity = useCallback(
    (city: string) => {
      setSelectedCity(city);
      setSaleRange(null);
    },
    []
  );

  const listingTotal = useMemo(
    () => cities.reduce((total, city) => total + city.listingCount, 0),
    [cities]
  );
  const covered = useMemo(() => cities.filter((city) => city.listingCount > 0).length, [cities]);

  return (
    <div className={pageShellClass('page')} aria-live="polite">
      <div className={PAGE_BAND}>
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
            <CityMarketLedger
              cities={cities}
              selected={selectedCity}
              onSelect={handleSelectCity}
            />
            <CityMarketDetail
              city={selected}
              scale={scale}
              saleFilter={
                selected && selectedHasSales
                  ? {
                      loading: saleLoading,
                      bounds: saleBounds,
                      range: saleRange,
                      totalCount: saleListings.length,
                      filteredCount: filteredSales.length,
                      filteredMedian,
                      onChange: setSaleRange,
                      onReset: () => setSaleRange(null),
                    }
                  : null
              }
            />
          </div>

          <div className="relative flex min-h-130 lg:min-h-180">
            {listingTotal > 0 ? (
              <CityMarketMap
                cities={cities}
                selected={selectedCity}
                onSelect={handleSelectCity}
                salePoints={salePoints}
              />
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
