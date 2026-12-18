'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import maplibregl, { type Popup as MaplibrePopup } from 'maplibre-gl';

import { useMaplibreMap } from '@/components/map/use-maplibre';
import { formatPrice, isRentalListing, priceCurrency } from '@/lib/format';
import { pinLabel, pricePinHtml } from '@/lib/map-pin';
import { cn } from '@/lib/utils';

import {
  computeBounds,
  computeCenter,
  type MapHandle,
  type PropertyMapPoint,
} from './property-map-utils';
import {
  clusterMapPoints,
  getClusterColor,
  type ClusteredMapItem,
} from './property-map-clustering';

export interface PropertyMapMaplibreProps {
  points: PropertyMapPoint[];
  className?: string;
  /** Receives the handle the page's zoom and fit buttons drive. */
  onReady?: (handle: MapHandle | null) => void;
  /** True while the map fills the window: it owns wheel and one-finger drag. */
  expanded?: boolean;
  showClusters?: boolean;
  clusterOptions?: { cellSizePx: number; maxZoomForClustering: number };
  onMarkerClick?: (point: PropertyMapPoint) => void;
  /** WebGL is missing or MapLibre could not start: the caller draws its fallback. */
  onUnavailable?: () => void;
}

/** A DOM node that holds the shared price chip. */
function priceElement(html: string): HTMLDivElement {
  const el = document.createElement('div');
  el.style.width = '96px';
  el.style.height = '22px';
  el.style.cursor = 'pointer';
  el.innerHTML = html;
  return el;
}

/** A DOM node for a cluster disc. */
function clusterElement(count: number, color: string): HTMLDivElement {
  const el = document.createElement('div');
  el.innerHTML = `<div style="min-width:30px;height:30px;padding:0 8px;background:${color};color:hsl(var(--background));border-radius:9999px;border:2px solid hsl(var(--background));box-shadow:0 1px 2px hsl(var(--foreground) / 0.35);display:flex;align-items:center;justify-content:center;font-weight:700;font-size:12px;line-height:1;cursor:pointer">${count}</div>`;
  return el;
}

/**
 * The default search map: MapLibre GL on OpenFreeMap vector tiles.
 *
 * The price pins and clusters are the same components and colours as the
 * Leaflet map, rendered as DOM markers. The scroll contract lives in
 * `useMaplibreMap`: normal mode leaves the wheel to the page and zooms on
 * Ctrl/⌘ + wheel or a trackpad pinch; expanded mode gives the map the wheel.
 */
export default function PropertyMapMaplibre({
  points,
  className,
  onReady,
  expanded = false,
  showClusters = true,
  clusterOptions,
  onMarkerClick,
  onUnavailable,
}: PropertyMapMaplibreProps) {
  const t = useTranslations('property');
  const tSearch = useTranslations('search');
  const locale = useLocale();
  const router = useRouter();
  const containerRef = useRef<HTMLDivElement | null>(null);

  const center = useMemo(
    () => computeCenter(points) ?? { lat: 52.2297, lon: 21.0122 },
    [points]
  );
  const { map, unavailable } = useMaplibreMap(containerRef, {
    center: [center.lon, center.lat],
    zoom: points.length ? 12 : 6,
    expanded,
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
    map.on('zoomend', sync);
    map.on('moveend', sync);
    return () => {
      map.off('zoomend', sync);
      map.off('moveend', sync);
    };
  }, [map]);

  const bounds = useMemo(() => computeBounds(points), [points]);
  const fitAll = useCallback(() => {
    if (!map || !bounds) return;
    const [[minLat, minLon], [maxLat, maxLon]] = bounds;
    map.fitBounds(
      [
        [minLon, minLat],
        [maxLon, maxLat],
      ],
      { padding: 40, maxZoom: 15, animate: false }
    );
  }, [map, bounds]);

  // The view follows the matches without an animation, like the Leaflet map.
  useEffect(() => {
    if (!map || !points.length) return;
    fitAll();
  }, [map, points, fitAll]);

  useEffect(() => {
    if (!map || !onReady) return;
    onReady({
      zoomIn: () => map.zoomIn(),
      zoomOut: () => map.zoomOut(),
      fitAll: () => fitAll(),
    });
    return () => onReady(null);
  }, [map, onReady, fitAll]);

  const items = useMemo(
    () =>
      showClusters
        ? clusterMapPoints(points, zoom, clusterOptions)
        : points.map((point) => ({ kind: 'point' as const, point })),
    [points, zoom, showClusters, clusterOptions]
  );

  // Rebuild the DOM markers whenever the items change. The marker DOM keeps
  // the design tokens, so a theme switch recolours the pins without a
  // rebuild.
  useEffect(() => {
    if (!map) return;
    const markers: maplibregl.Marker[] = [];

    const openPointPopup = (point: PropertyMapPoint, lngLat: [number, number]) => {
      popupRef.current?.remove();
      const content = document.createElement('div');
      content.className = 'space-y-1 text-app leading-5';

      const title = document.createElement('div');
      title.className = 'font-semibold';
      title.textContent = point.title ?? t('card.untitled');
      content.appendChild(title);

      const where = document.createElement('div');
      where.className = 'text-muted-foreground';
      where.textContent =
        [point.city, point.country].filter(Boolean).join(', ') || t('card.locationUnavailable');
      content.appendChild(where);

      const price = document.createElement('div');
      price.className = 'font-medium';
      price.textContent =
        typeof point.price === 'number'
          ? isRentalListing(point)
            ? t('card.perMonth', {
                price: formatPrice(point.price, priceCurrency(point.currency), locale),
              })
            : formatPrice(point.price, priceCurrency(point.currency), locale)
          : t('card.priceOnRequest');
      content.appendChild(price);

      if (point.id) {
        const link = document.createElement('a');
        link.href = `/${locale}/property/${point.id}`;
        link.className = 'mt-1 inline-block underline underline-offset-4';
        link.textContent = t('card.viewDetails');
        link.addEventListener('click', (event) => {
          event.preventDefault();
          router.push(`/${locale}/property/${point.id}`);
        });
        content.appendChild(link);
      }

      popupRef.current = new maplibregl.Popup({
        offset: 14,
        maxWidth: '280px',
        className: 'aire-map-popup',
      })
        .setLngLat(lngLat)
        .setDOMContent(content)
        .addTo(map);
    };

    for (const item of items) {
      if (item.kind === 'point') {
        const p = item.point;
        const resolved = priceCurrency(p.currency);
        const rent = isRentalListing(p);
        const amount = pinLabel(p.price, resolved, locale);
        const label = rent && typeof p.price === 'number' ? t('card.perMonth', { price: amount }) : amount;
        const element = priceElement(pricePinHtml(label, false));
        element.setAttribute('data-testid', 'map-price-pin');
        element.addEventListener('click', (event) => {
          event.stopPropagation();
          if (onMarkerClick) onMarkerClick(p);
          else openPointPopup(p, [p.lon, p.lat]);
        });
        const marker = new maplibregl.Marker({ element, anchor: 'center' })
          .setLngLat([p.lon, p.lat])
          .addTo(map);
        markers.push(marker);
      } else {
        const cluster: Extract<ClusteredMapItem, { kind: 'cluster' }> = item;
        const element = clusterElement(
          cluster.count,
          getClusterColor(cluster.dominantType, cluster.isMixed)
        );
        element.setAttribute('data-testid', 'map-cluster');
        const titles = cluster.points
          .map((p) => p.title ?? t('card.untitled'))
          .filter(Boolean)
          .slice(0, 5);
        element.addEventListener('click', (event) => {
          event.stopPropagation();
          const clusterBounds = computeBounds(cluster.points);
          if (!clusterBounds) {
            map.easeTo({ center: [cluster.lon, cluster.lat], zoom: Math.min(zoom + 2, 18) });
            return;
          }
          const [[minLat, minLon], [maxLat, maxLon]] = clusterBounds;
          map.fitBounds(
            [
              [minLon, minLat],
              [maxLon, maxLat],
            ],
            { padding: 40, maxZoom: Math.min(zoom + 2, 18), animate: false }
          );
        });

        popupRef.current?.remove();
        const content = document.createElement('div');
        content.className = 'space-y-2 text-app leading-5';
        const heading = document.createElement('div');
        heading.className = 'font-semibold';
        heading.textContent = t('map.propertiesInArea', { count: cluster.count });
        content.appendChild(heading);
        if (titles.length) {
          const list = document.createElement('ul');
          list.className = 'list-disc space-y-1 pl-4';
          for (const title of titles) {
            const li = document.createElement('li');
            li.textContent = title;
            list.appendChild(li);
          }
          content.appendChild(list);
        } else {
          const hint = document.createElement('div');
          hint.textContent = tSearch('mapZoomHint');
          content.appendChild(hint);
        }
        const marker = new maplibregl.Marker({
          element,
          anchor: 'center',
        })
          .setLngLat([cluster.lon, cluster.lat])
          .addTo(map);
        markers.push(marker);
      }
    }

    return () => {
      popupRef.current?.remove();
      popupRef.current = null;
      for (const marker of markers) marker.remove();
    };
  }, [map, items, locale, router, t, tSearch, onMarkerClick, zoom]);

  useEffect(() => {
    return () => {
      popupRef.current?.remove();
      popupRef.current = null;
    };
  }, []);

  return (
    <div
      className={cn('h-full w-full', className)}
      data-testid="property-map-maplibre"
      data-zoom={zoom.toFixed(2)}
      title={tSearch('map.ctrlScrollHint')}
    >
      <div ref={containerRef} className="h-full w-full" />
    </div>
  );
}
