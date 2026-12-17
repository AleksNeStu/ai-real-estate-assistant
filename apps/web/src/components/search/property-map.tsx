'use client';

import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { divIcon, type LatLngBoundsExpression } from 'leaflet';
import { MapContainer, Marker, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet';
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';

import { MapTileTheme } from '@/components/ui/map-tile-theme';
import { formatPrice, isRentalListing, priceCurrency } from '@/lib/format';
import { pinLabel, pricePin } from '@/lib/map-pin';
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
import {
  CtrlWheelZoom,
  ResizeSync,
  tileLayerOptions,
  useRetinaTiles,
} from './map-gestures';

/**
 * The tiles in the two themes.
 *
 * The prototype paints the map through one filter: the tiles are grey, and
 * in the dark theme they are inverted as well, so the map belongs to the
 * page instead of shouting over it. The filter is set on the tile pane
 * itself, because that is the only place Leaflet keeps the raster layer.
 * Every map in the application uses the same primitive: `MapTileTheme`.
 */

/**
 * The view that holds every match.
 *
 * The fit happens before the tiles are asked for, and it happens without an
 * animation: a view that moves under a mounted tile layer makes the browser
 * cancel the tiles it has already asked for, and every one of them was a
 * request that went nowhere. The search map asks for the tiles of zoom 12 on
 * mount and moves to the matches' zoom a moment later — the abort was
 * visible in the browser's own network log, and the gate that watches the
 * tiles fail on it.
 */
function FitBounds({
  bounds,
  onFitted,
  refitKey,
}: {
  bounds: LatLngBoundsExpression | null;
  onFitted: () => void;
  /** Changes when the raster density changes: the view is fitted again. */
  refitKey: string;
}) {
  const map = useMap();
  useEffect(() => {
    if (!bounds) return;
    map.fitBounds(bounds, { padding: [24, 24], animate: false });
    onFitted();
  }, [bounds, map, onFitted, refitKey]);
  return null;
}

/** Hands the page the buttons' handle once Leaflet's map exists. */
function MapReady({
  bounds,
  onReady,
}: {
  bounds: LatLngBoundsExpression | null;
  onReady?: (handle: MapHandle | null) => void;
}) {
  const map = useMap();
  useEffect(() => {
    if (!onReady) return;
    onReady({
      zoomIn: () => map.zoomIn(),
      zoomOut: () => map.zoomOut(),
      fitAll: () => {
        if (bounds) map.fitBounds(bounds, { padding: [24, 24] });
      },
    });
    return () => onReady(null);
  }, [map, bounds, onReady]);
  return null;
}

function ZoomTracker({ onZoomChange }: { onZoomChange: (zoom: number) => void }) {
  const map = useMapEvents({
    zoomend: () => onZoomChange(map.getZoom()),
    moveend: () => onZoomChange(map.getZoom()),
  });
  useEffect(() => {
    onZoomChange(map.getZoom());
  }, [map, onZoomChange]);
  return null;
}

function ClusterMarker({
  cluster,
  zoom,
  icon,
  children,
}: {
  cluster: Extract<ClusteredMapItem, { kind: 'cluster' }>;
  zoom: number;
  icon: ReturnType<typeof divIcon>;
  children: ReactNode;
}) {
  const map = useMap();
  const onClick = useCallback(() => {
    const bounds = computeBounds(cluster.points);
    if (!bounds) {
      const nextZoom = Math.min(zoom + 2, 18);
      map.setView([cluster.lat, cluster.lon], nextZoom);
      return;
    }

    const maxZoom = Math.min(zoom + 2, 18);
    map.fitBounds(bounds, { padding: [24, 24], maxZoom });
  }, [cluster.lat, cluster.lon, cluster.points, map, zoom]);

  return (
    <Marker position={[cluster.lat, cluster.lon]} icon={icon} eventHandlers={{ click: onClick }}>
      {children}
    </Marker>
  );
}

export default function PropertyMap({
  points,
  className,
  onReady,
}: {
  points: PropertyMapPoint[];
  className?: string;
  /** Receives the handle the page's zoom and fit buttons drive. */
  onReady?: (handle: MapHandle | null) => void;
}) {
  const t = useTranslations('property');
  const tSearch = useTranslations('search');
  const locale = useLocale();
  const center = useMemo(() => computeCenter(points) ?? { lat: 52.2297, lon: 21.0122 }, [points]);
  const bounds = useMemo(() => computeBounds(points), [points]);
  const [zoom, setZoom] = useState(12);
  const onZoomChange = useCallback((nextZoom: number) => setZoom(nextZoom), []);
  // The tiles are asked for after the fit, never before it.
  const [fitted, setFitted] = useState(false);
  const onFitted = useCallback(() => setFitted(true), []);
  // Doubled tiles on a device pixel ratio above 1, re-read when the browser
  // zoom changes it.
  const retina = useRetinaTiles();
  const tileDensity = retina ? 'retina' : 'standard';
  const items = useMemo(() => clusterMapPoints(points, zoom), [points, zoom]);

  // The pin is the price. A dot tells the visitor where a listing is; the
  // price tells them whether it is worth the click, and the popup opens on
  // the same number. The landing's map draws the same pin (see
  // `@/lib/map-pin`), so the two maps of the product speak one language.
  //
  // The icons are cached by price: a new icon object would make Leaflet
  // rebuild the marker on every render.
  const iconCache = useMemo(() => new Map<string, ReturnType<typeof pricePin>>(), []);

  const markerIcon = useCallback(
    (price?: number, currency?: string, rent = false) => {
      const resolved = priceCurrency(currency);
      const key = `${price ?? 'none'}|${resolved}|${rent ? 'rent' : 'sale'}`;
      const cached = iconCache.get(key);
      if (cached) return cached;
      const amount = pinLabel(price, resolved, locale);
      // A rent pin reads per month, like the row it belongs to.
      const label =
        rent && typeof price === 'number' ? t('card.perMonth', { price: amount }) : amount;
      const icon = pricePin(label, false);
      iconCache.set(key, icon);
      return icon;
    },
    [iconCache, locale, t]
  );

  const getClusterIcon = useCallback(
    (count: number, color: string) =>
      divIcon({
        className: '',
        html: `<div style="min-width:30px;height:30px;padding:0 8px;background:${color};color:hsl(var(--background));border-radius:9999px;border:2px solid hsl(var(--background));box-shadow:0 1px 2px hsl(var(--foreground) / 0.35);display:flex;align-items:center;justify-content:center;font-weight:700;font-size:12px;line-height:1">${count}</div>`,
        iconSize: [30, 30],
        iconAnchor: [15, 15],
      }),
    []
  );

  return (
    <div
      className={cn(
        'relative h-105 w-full overflow-hidden border-b border-border bg-muted/40 text-card-foreground',
        className
      )}
    >
      <div
        className="h-full w-full"
        aria-label={tSearch('propertyMap')}
        role="application"
        title={tSearch('map.ctrlScrollHint')}
      >
        <MapContainer
          center={[center.lat, center.lon]}
          zoom={12}
          scrollWheelZoom={false}
          zoomControl={!onReady}
          className="h-full w-full"
        >
          {/* The tiles come after the fit: a tile layer that is mounted
              before the view has settled asks for the tiles of a view the
              map abandons a moment later, and the browser cancels every one
              of them. With nothing to fit (no listing yet) the layer mounts
              at once, so the map is never a grey box. A change of density
              rebuilds the layer, which is how the sharper tiles replace the
              plain ones. */}
          {(!bounds || fitted) && (
            <TileLayer
              key={tileDensity}
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="/api/tiles/{z}/{x}/{y}"
              {...tileLayerOptions(retina)}
            />
          )}
          <FitBounds
            bounds={bounds as LatLngBoundsExpression | null}
            onFitted={onFitted}
            refitKey={tileDensity}
          />
          <MapReady bounds={bounds as LatLngBoundsExpression | null} onReady={onReady} />
          <ZoomTracker onZoomChange={onZoomChange} />
          <MapTileTheme />
          <CtrlWheelZoom />
          <ResizeSync />
          {items.map((item) => {
            if (item.kind === 'point') {
              const p = item.point;
              return (
                <Marker
                  key={p.id}
                  position={[p.lat, p.lon]}
                  icon={markerIcon(p.price, p.currency, isRentalListing(p))}
                >
                  <Popup>
                    <div className="space-y-1">
                      <div className="font-semibold">{p.title ?? t('card.untitled')}</div>
                      <div className="text-app">
                        {[p.city, p.country].filter(Boolean).join(', ') ||
                          t('card.locationUnavailable')}
                      </div>
                      <div className="text-app font-medium">
                        {typeof p.price === 'number'
                          ? isRentalListing(p)
                            ? t('card.perMonth', {
                                price: formatPrice(p.price, priceCurrency(p.currency), locale),
                              })
                            : formatPrice(p.price, priceCurrency(p.currency), locale)
                          : t('card.priceOnRequest')}
                      </div>
                      {p.id ? (
                        <Link
                          href={`/${locale}/property/${p.id}`}
                          className="mt-1 inline-block text-app underline underline-offset-4"
                        >
                          {t('card.viewDetails')}
                        </Link>
                      ) : null}
                    </div>
                  </Popup>
                </Marker>
              );
            }

            const titles = item.points
              .map((p) => p.title ?? t('card.untitled'))
              .filter(Boolean)
              .slice(0, 5);

            return (
              <ClusterMarker
                key={item.id}
                cluster={item}
                zoom={zoom}
                icon={getClusterIcon(item.count, getClusterColor(item.dominantType, item.isMixed))}
              >
                <Popup>
                  <div className="space-y-2">
                    <div className="font-semibold">
                      {t('map.propertiesInArea', { count: item.count })}
                    </div>
                    {titles.length ? (
                      <ul className="list-disc pl-4 text-app space-y-1">
                        {titles.map((t, idx) => (
                          <li key={`${item.id}-t-${idx}`}>{t}</li>
                        ))}
                      </ul>
                    ) : (
                      <div className="text-app">{tSearch('mapZoomHint')}</div>
                    )}
                  </div>
                </Popup>
              </ClusterMarker>
            );
          })}
        </MapContainer>
      </div>
    </div>
  );
}
