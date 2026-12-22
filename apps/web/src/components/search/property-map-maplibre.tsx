'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import maplibregl, { type Popup as MaplibrePopup } from 'maplibre-gl';

import { listingPopup } from '@/components/map/listing-popup';
import { addMapMarker, highlightMarker } from '@/components/map/map-markers';
import { useHeatmapLayer } from '@/components/map/use-heatmap-layer';
import { toLngLatBox, useMaplibreMap } from '@/components/map/use-maplibre';
import { formatPrice, isRentalListing, priceCurrency } from '@/lib/format';
import { countDiscHtml, pinLabel, pricePinHtml } from '@/lib/map-marker-html';
import { cn } from '@/lib/utils';

import {
  computeBounds,
  computeCenter,
  type HeatmapMode,
  type MapHandle,
  type PropertyMapPoint,
} from './property-map-utils';
import { clusterMapPoints, MAX_UNCLUSTERED_POINTS } from './property-map-clustering';

export interface PropertyMapMaplibreProps {
  points: PropertyMapPoint[];
  className?: string;
  /** Receives the handle the page's zoom and fit buttons drive. */
  onReady?: (handle: MapHandle | null) => void;
  /** True while the map fills the window: it owns wheel and one-finger drag. */
  expanded?: boolean;
  showClusters?: boolean;
  clusterOptions?: { cellSizePx: number; maxZoomForClustering: number };
  showHeatmap?: boolean;
  heatmapMode?: HeatmapMode;
  heatmapIntensity?: number;
  /** The listing the page is pointing at (its row is hovered or focused). */
  highlightedId?: string | null;
  onHighlight?: (id: string | null) => void;
  onMarkerClick?: (point: PropertyMapPoint) => void;
  /** WebGL is missing or MapLibre could not start: the caller draws its fallback. */
  onUnavailable?: () => void;
}

/**
 * The map of listings: MapLibre GL on OpenFreeMap vector tiles.
 *
 * The page hands over points; the marks, the camera, the styles and the
 * gestures are the shared map layer (`components/map/`), so the search, an
 * agent's page and the city map are one map with different data.
 */
export default function PropertyMapMaplibre({
  points,
  className,
  onReady,
  expanded = false,
  showClusters = true,
  clusterOptions,
  showHeatmap = false,
  heatmapMode = 'density',
  heatmapIntensity = 1,
  highlightedId = null,
  onHighlight,
  onMarkerClick,
  onUnavailable,
}: PropertyMapMaplibreProps) {
  const t = useTranslations('property');
  const tSearch = useTranslations('search');
  const locale = useLocale();
  const router = useRouter();
  const containerRef = useRef<HTMLDivElement | null>(null);

  const center = useMemo(() => computeCenter(points) ?? { lat: 52.2297, lon: 21.0122 }, [points]);
  const bounds = useMemo(() => toLngLatBox(computeBounds(points)), [points]);
  const { map, unavailable, zoomIn, zoomOut, fitAll } = useMaplibreMap(containerRef, {
    center: [center.lon, center.lat],
    zoom: points.length ? 12 : 6,
    expanded,
    bounds,
  });

  useEffect(() => {
    if (unavailable) onUnavailable?.();
  }, [unavailable, onUnavailable]);

  const [zoom, setZoom] = useState(12);
  const popupRef = useRef<MaplibrePopup | null>(null);

  useEffect(() => {
    if (!map) return;
    const sync = () => setZoom(map.getZoom());
    sync();
    map.on('moveend', sync);
    return () => {
      map.off('moveend', sync);
    };
  }, [map]);

  useEffect(() => {
    if (!map || !onReady) return;
    onReady({ zoomIn, zoomOut, fitAll });
    return () => onReady(null);
  }, [map, onReady, zoomIn, zoomOut, fitAll]);

  useHeatmapLayer(map, {
    points,
    enabled: showHeatmap,
    mode: heatmapMode,
    intensity: heatmapIntensity,
  });

  // The grouping only depends on the zoom when there is enough to group: a
  // small result keeps its markers (and the open popup) through every zoom.
  const groupingZoom = points.length > MAX_UNCLUSTERED_POINTS ? Math.round(zoom * 2) / 2 : 0;
  const items = useMemo(
    () =>
      showClusters
        ? clusterMapPoints(points, groupingZoom, clusterOptions)
        : points.map((point) => ({ kind: 'point' as const, point })),
    [points, groupingZoom, showClusters, clusterOptions]
  );

  useEffect(() => {
    if (!map) return;
    const markers: maplibregl.Marker[] = [];

    const price = (point: PropertyMapPoint, amount: string) =>
      isRentalListing(point) && typeof point.price === 'number'
        ? t('card.perMonth', { price: amount })
        : amount;

    const open = (point: PropertyMapPoint) => {
      popupRef.current?.remove();
      const content = listingPopup(
        point,
        {
          title: point.title ?? t('card.untitled'),
          where:
            [point.city, point.country].filter(Boolean).join(', ') || t('card.locationUnavailable'),
          price:
            typeof point.price === 'number'
              ? price(point, formatPrice(point.price, priceCurrency(point.currency), locale) ?? '')
              : t('card.priceOnRequest'),
          details: t('card.viewDetails'),
          href: `/${locale}/property/${point.id}`,
        },
        (href) => router.push(href)
      );
      popupRef.current = new maplibregl.Popup({
        offset: 18,
        maxWidth: '280px',
        className: 'aire-map-popup',
      })
        .setLngLat([point.lon, point.lat])
        .setDOMContent(content)
        .addTo(map);
    };

    for (const item of items) {
      if (item.kind === 'point') {
        const { point } = item;
        const label = price(point, pinLabel(point.price, priceCurrency(point.currency), locale));
        markers.push(
          addMapMarker(map, {
            html: pricePinHtml(label),
            lngLat: [point.lon, point.lat],
            label: `${label}, ${point.title ?? t('card.untitled')}`,
            testId: 'map-price-pin',
            data: { id: point.id },
            onActivate: () => (onMarkerClick ? onMarkerClick(point) : open(point)),
            onHighlight: onHighlight ? (on) => onHighlight(on ? point.id : null) : undefined,
          })
        );
        continue;
      }
      markers.push(
        addMapMarker(map, {
          html: countDiscHtml(item.count),
          lngLat: [item.lon, item.lat],
          label: t('map.propertiesInArea', { count: item.count }),
          testId: 'map-cluster',
          onActivate: () => {
            const box = toLngLatBox(computeBounds(item.points));
            if (!box) return;
            map.fitBounds(box, {
              padding: 60,
              maxZoom: Math.min(map.getZoom() + 2, 18),
              animate: false,
            });
          },
        })
      );
    }

    return () => {
      popupRef.current?.remove();
      popupRef.current = null;
      for (const marker of markers) marker.remove();
    };
  }, [map, items, locale, router, t, onMarkerClick, onHighlight]);

  useEffect(() => {
    highlightMarker(containerRef.current, highlightedId);
  }, [highlightedId, items, map]);

  return (
    <div
      className={cn('h-full w-full', className)}
      data-testid="property-map-maplibre"
      data-zoom={zoom.toFixed(2)}
      data-heatmap={showHeatmap ? heatmapMode : 'off'}
      title={tSearch('map.ctrlScrollHint')}
    >
      <div ref={containerRef} className="h-full w-full" />
    </div>
  );
}
