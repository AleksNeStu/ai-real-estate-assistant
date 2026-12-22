'use client';

import { useTranslations } from 'next-intl';

import type { CityMarketSummary } from './city-market-stats';

/** A filtered sale listing drawn over the selected city. */
export interface CitySalePoint {
  id: string;
  lat: number;
  lon: number;
  price: number;
  currency?: string | null;
  title?: string | null;
}

export interface CityMarketMapProps {
  cities: CityMarketSummary[];
  /** The city the ledger and the detail panel are showing. */
  selected: string | null;
  onSelect: (city: string) => void;
  /** The filtered sale listings of the selected city, drawn as price pins. */
  salePoints?: CitySalePoint[];
  className?: string;
}

/**
 * The box a picked city opens on. It is a fixed frame around the centre and
 * not the bounds of its listings: the price range filters those, and a map
 * that moves while a slider is dragged cannot be read.
 */
export function cityFrame(city: CityMarketSummary): [[number, number], [number, number]] {
  return [
    [city.lat - 0.07, city.lon - 0.11],
    [city.lat + 0.07, city.lon + 0.11],
  ];
}

export function cityBounds(cities: CityMarketSummary[]): [[number, number], [number, number]] | null {
  if (!cities.length) return null;
  const lats = cities.map((city) => city.lat);
  const lons = cities.map((city) => city.lon);
  return [
    [Math.min(...lats), Math.min(...lons)],
    [Math.max(...lats), Math.max(...lons)],
  ];
}

export function CityMapLegend() {
  const t = useTranslations('pages.cityOverview');
  return (
    <div className="absolute left-4 top-4 z-[900] max-w-[calc(100%-5.5rem)] flex flex-wrap items-center gap-3 rounded-md border border-border bg-background px-2.5 py-1.5 text-annot leading-4 text-muted-foreground">
      <span className="flex items-center gap-1.5">
        <span className="size-2.5 rounded-full bg-foreground" aria-hidden="true" />
        {t('map.legend.listings')}
      </span>
      <span className="flex items-center gap-1.5">
        <span
          className="size-2.5 rounded-full border border-dashed border-muted-foreground"
          aria-hidden="true"
        />
        {t('map.legend.empty')}
      </span>
    </div>
  );
}
