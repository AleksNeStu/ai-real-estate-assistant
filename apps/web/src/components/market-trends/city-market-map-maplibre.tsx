'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';

import { MapShell } from '@/components/map/map-shell';
import { MapZoomControls } from '@/components/map/map-zoom-controls';
import { useMaplibreMap } from '@/components/map/use-maplibre';
import { pinLabel, pricePinHtml } from '@/lib/map-pin';
import { cn } from '@/lib/utils';
import type { MapHandle } from '@/components/search/property-map-utils';
import {
  cityBounds,
  cityMarkerHtml,
  CityMapLegend,
  type CityMarketMapProps,
} from './city-market-map-shared';

/**
 * The default city map: MapLibre GL on OpenFreeMap vector tiles. The city
 * discs and the filtered sale price pins are DOM markers, so they carry the
 * design tokens and recolour with the theme.
 */
export default function CityMarketMapMaplibre({
  cities,
  selected,
  onSelect,
  salePoints,
  className,
}: CityMarketMapProps) {
  const t = useTranslations('pages.cityOverview');
  const locale = useLocale();
  const router = useRouter();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [expanded, setExpanded] = useState(false);

  const { map } = useMaplibreMap(containerRef, {
    center: [19.2, 51.9],
    zoom: 6,
    expanded,
  });

  const bounds = useMemo(() => cityBounds(cities), [cities]);
  const handle = useMemo<MapHandle | null>(() => {
    if (!map) return null;
    return {
      zoomIn: () => map.zoomIn(),
      zoomOut: () => map.zoomOut(),
      fitAll: () => {
        if (!bounds) return;
        const [[minLat, minLon], [maxLat, maxLon]] = bounds;
        map.fitBounds(
          [
            [minLon, minLat],
            [maxLon, maxLat],
          ],
          { padding: 40, maxZoom: 8, animate: false }
        );
      },
    };
  }, [map, bounds]);

  useEffect(() => {
    if (!map) return;
    const markers: maplibregl.Marker[] = [];

    for (const city of cities) {
      const element = document.createElement('div');
      element.style.width = '48px';
      element.style.height = '48px';
      element.style.display = 'flex';
      element.style.alignItems = 'center';
      element.style.justifyContent = 'center';
      element.innerHTML = cityMarkerHtml(city.listingCount, city.city === selected);
      element.setAttribute('data-testid', 'city-marker');
      element.setAttribute('data-city', city.city);
      element.setAttribute('role', 'button');
      element.setAttribute('tabindex', '0');
      element.setAttribute('aria-label', `${city.label}: ${city.listingCount}`);
      element.style.cursor = 'pointer';
      element.addEventListener('click', () => onSelect(city.city));
      element.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          onSelect(city.city);
        }
      });
      markers.push(
        new maplibregl.Marker({ element, anchor: 'center' })
          .setLngLat([city.lon, city.lat])
          .addTo(map)
      );
    }

    for (const point of salePoints ?? []) {
      const element = document.createElement('div');
      element.style.width = '96px';
      element.style.height = '22px';
      element.style.cursor = 'pointer';
      element.innerHTML = pricePinHtml(
        pinLabel(point.price, point.currency ?? 'PLN', locale),
        false
      );
      element.setAttribute('data-testid', 'city-sale-pin');
      element.setAttribute('title', point.title ?? '');
      element.addEventListener('click', (event) => {
        event.stopPropagation();
        router.push(`/${locale}/property/${point.id}`);
      });
      markers.push(
        new maplibregl.Marker({ element, anchor: 'center' })
          .setLngLat([point.lon, point.lat])
          .addTo(map)
      );
    }

    return () => {
      for (const marker of markers) marker.remove();
    };
  }, [map, cities, selected, salePoints, onSelect, locale, router]);

  return (
    <MapShell
      expanded={expanded}
      onExpandedChange={setExpanded}
      title={t('map.title')}
      ariaLabel={t('map.aria')}
      testId="city-map-frame"
      className={cn('min-h-130 w-full flex-1 lg:min-h-180', className)}
      controls={
        <MapZoomControls
          onZoomIn={() => handle?.zoomIn()}
          onZoomOut={() => handle?.zoomOut()}
          onFitAll={() => handle?.fitAll()}
          expanded={expanded}
          onToggleExpand={() => setExpanded((value) => !value)}
        />
      }
      footer={<CityMapLegend />}
    >
      <div
        ref={containerRef}
        className="h-full w-full"
        data-testid="city-map-maplibre"
        title={t('map.hint')}
      />
    </MapShell>
  );
}
