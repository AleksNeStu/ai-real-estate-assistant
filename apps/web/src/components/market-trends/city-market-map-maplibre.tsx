'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type maplibregl from 'maplibre-gl';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';

import { addMapMarker } from '@/components/map/map-markers';
import { MapShell } from '@/components/map/map-shell';
import { MapZoomControls } from '@/components/map/map-zoom-controls';
import { toLngLatBox, useMaplibreMap } from '@/components/map/use-maplibre';
import { clusterMapPoints } from '@/components/search/property-map-clustering';
import { computeBounds } from '@/components/search/property-map-utils';
import { countDiscHtml, pinLabel, pricePinHtml } from '@/lib/map-marker-html';
import { cn } from '@/lib/utils';
import {
  cityBounds,
  cityFrame,
  CityMapLegend,
  type CityMarketMapProps,
} from './city-market-map-shared';

/** From this zoom a city is a place with listings, below it a disc on the country. */
const LISTINGS_ZOOM = 9;

/**
 * The default city map: MapLibre GL on OpenFreeMap vector tiles, drawn with
 * the shared map layer.
 *
 * It opens on every city of the catalogue. Picking a city - on the map or in
 * the table beside it - travels there, and the city's sale listings appear as
 * price chips once the map is close enough to tell them apart: on the country
 * view a hundred of them were one unreadable pile over the city's own disc.
 */
export default function CityMarketMapMaplibre({
  cities,
  selected,
  onSelect,
  salePoints,
  className,
  onUnavailable,
}: CityMarketMapProps & { onUnavailable?: () => void }) {
  const t = useTranslations('pages.cityOverview');
  const tProperty = useTranslations('property');
  const locale = useLocale();
  const router = useRouter();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [expanded, setExpanded] = useState(false);

  // The city the map has travelled to; null is the whole country.
  const [focus, setFocus] = useState<string | null>(null);
  const opened = useRef(selected);
  useEffect(() => {
    // The selection the page opens with is a default, not a choice.
    if (selected === opened.current) return;
    opened.current = null;
    setFocus(selected);
  }, [selected]);

  const bounds = useMemo(() => {
    const target = cities.find((city) => city.city === focus);
    return toLngLatBox(target ? cityFrame(target) : cityBounds(cities));
  }, [cities, focus]);

  const { map, unavailable, zoomIn, zoomOut, fitAll } = useMaplibreMap(containerRef, {
    center: [19.2, 51.9],
    zoom: 5,
    expanded,
    bounds,
    fitMaxZoom: 13,
    animate: true,
  });

  useEffect(() => {
    if (unavailable) onUnavailable?.();
  }, [unavailable, onUnavailable]);

  const [zoom, setZoom] = useState(5);
  useEffect(() => {
    if (!map) return;
    const sync = () => setZoom(Math.round(map.getZoom() * 2) / 2);
    sync();
    map.on('moveend', sync);
    return () => {
      map.off('moveend', sync);
    };
  }, [map]);

  const pick = useCallback(
    (city: string) => {
      setFocus(city);
      onSelect(city);
    },
    [onSelect]
  );

  /** Back to the country; a second press while there only refits it. */
  const showAll = useCallback(() => {
    setFocus(null);
    fitAll();
  }, [fitAll]);

  const near = zoom >= LISTINGS_ZOOM;

  useEffect(() => {
    if (!map) return;
    const markers: maplibregl.Marker[] = [];

    for (const city of cities) {
      const isSelected = city.city === selected;
      // Close to the picked city its own chips take the place of its disc.
      if (near && isSelected && salePoints?.length) continue;
      markers.push(
        addMapMarker(map, {
          html: countDiscHtml(city.listingCount, isSelected),
          lngLat: [city.lon, city.lat],
          label: `${city.label}: ${city.listingCount}`,
          testId: 'city-marker',
          data: { city: city.city },
          onActivate: () => pick(city.city),
        })
      );
    }

    const points = (salePoints ?? []).map((point) => ({
      ...point,
      title: point.title ?? undefined,
      currency: point.currency ?? undefined,
    }));
    const listings = near ? clusterMapPoints(points, zoom, SALE_CLUSTERS) : [];
    for (const item of listings) {
      if (item.kind === 'cluster') {
        markers.push(
          addMapMarker(map, {
            html: countDiscHtml(item.count),
            lngLat: [item.lon, item.lat],
            label: tProperty('map.propertiesInArea', { count: item.count }),
            testId: 'city-sale-cluster',
            onActivate: () => {
              const box = toLngLatBox(computeBounds(item.points));
              if (box)
                map.fitBounds(box, { padding: 60, maxZoom: map.getZoom() + 2, animate: false });
            },
          })
        );
        continue;
      }
      const { point } = item;
      const price = pinLabel(point.price, point.currency ?? 'PLN', locale);
      markers.push(
        addMapMarker(map, {
          html: pricePinHtml(price),
          lngLat: [point.lon, point.lat],
          label: [price, point.title].filter(Boolean).join(', '),
          testId: 'city-sale-pin',
          data: { id: point.id },
          onActivate: () => router.push(`/${locale}/property/${point.id}`),
        })
      );
    }

    return () => {
      for (const marker of markers) marker.remove();
    };
  }, [map, cities, selected, salePoints, near, zoom, pick, locale, router, tProperty]);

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
          testIdPrefix="city-map"
          onZoomIn={zoomIn}
          onZoomOut={zoomOut}
          onFitAll={showAll}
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
        data-zoom={zoom}
        title={t('map.hint')}
      />
    </MapShell>
  );
}

const SALE_CLUSTERS = { maxPointsWithoutClustering: 12, cellSizePx: 90 };
