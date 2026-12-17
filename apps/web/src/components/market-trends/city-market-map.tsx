'use client';

import dynamic from 'next/dynamic';

import { resolveMapProvider } from '@/lib/map-provider';
import CityMarketMapMaplibre from './city-market-map-maplibre';
import type { CityMarketMapProps } from './city-market-map-shared';

const CityMarketMapLeaflet = dynamic(() => import('./city-market-map-leaflet'), {
  ssr: false,
  loading: () => <div className="h-full min-h-130 w-full animate-pulse bg-muted/40 lg:min-h-180" />,
});

/**
 * The city map. MapLibre GL on OpenFreeMap is the default; the raster
 * Leaflet fallback loads only when `NEXT_PUBLIC_MAP_PROVIDER=leaflet`.
 */
export function CityMarketMap(props: CityMarketMapProps) {
  if (resolveMapProvider() === 'leaflet') return <CityMarketMapLeaflet {...props} />;
  return <CityMarketMapMaplibre {...props} />;
}

export type { CityMarketMapProps, CitySalePoint } from './city-market-map-shared';

export default CityMarketMap;
