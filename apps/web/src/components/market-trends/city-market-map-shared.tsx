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

/** The marker of one city: a disc with the count, or a dashed empty ring. */
export function cityMarkerHtml(count: number, isSelected: boolean): string {
  const size = count >= 50 ? 40 : count >= 10 ? 34 : 28;
  if (count === 0) {
    return `<div style="width:${size}px;height:${size}px;border-radius:9999px;border:1px dashed hsl(var(--muted-foreground));background:hsl(var(--background))"></div>`;
  }
  const background = isSelected ? 'hsl(var(--foreground))' : 'hsl(var(--chart-1))';
  const colour = 'hsl(var(--background))';
  return `<div style="min-width:${size}px;height:${size}px;padding:0 8px;box-sizing:border-box;background:${background};color:${colour};border-radius:9999px;border:2px solid hsl(var(--background));box-shadow:0 1px 2px hsl(var(--foreground) / 0.3);display:flex;align-items:center;justify-content:center;font:600 12px Geist,system-ui,sans-serif">${count}</div>`;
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
    <div className="absolute bottom-4 left-4 z-[900] flex flex-wrap items-center gap-3 rounded-md border border-border bg-background px-2.5 py-1.5 text-annot leading-4 text-muted-foreground">
      <span className="flex items-center gap-1.5">
        <span className="size-2.5 rounded-full bg-chart-1" aria-hidden="true" />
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
