'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { type LatLngBoundsExpression } from 'leaflet';
import { MapContainer, Marker, TileLayer, useMap } from 'react-leaflet';
import { useTranslations } from 'next-intl';

import { MapTileTheme } from '@/components/ui/map-tile-theme';
import { priceCurrency } from '@/lib/format';
import { pinLabel, pricePin } from '@/lib/map-pin';
import { cn } from '@/lib/utils';

/**
 * The map of the hero instrument: the matches, on the map they sit on.
 *
 * It is the same primitive the search page uses - Leaflet, the OpenStreetMap
 * raster tiles, the house tile theme - so the landing shows the product
 * rather than a picture of it. The README promises a map on the landing
 * ("a parsed query, a map and three priced rows"), and until now the panel
 * was a hand-drawn grid: the claim and the rendering disagreed.
 *
 * The tiles need no key and no account, so a self-hoster gets a working map
 * out of the box, exactly as the search page already does.
 */

export type HeroMapPoint = {
  id: string;
  lat: number;
  lon: number;
  price?: number;
  currency?: string;
  /** The pin's text when the caller has already written it (a rent reads per month). */
  label?: string;
};

/**
 * The view that holds every match.
 *
 * The fit happens before the tiles are asked for, and it happens without an
 * animation: a view that moves under a mounted tile layer makes the browser
 * cancel the tiles it has already asked for, and every one of them was a
 * request that went nowhere.
 */
function FitBounds({
  bounds,
  onFitted,
}: {
  bounds: LatLngBoundsExpression | null;
  onFitted: () => void;
}) {
  const map = useMap();

  useEffect(() => {
    if (!bounds) return;
    map.fitBounds(bounds, { padding: [28, 28], animate: false });
    onFitted();
  }, [bounds, map, onFitted]);

  return null;
}

/**
 * The pin is the price, and the price is the price the row below shows.
 *
 * The pin itself lives in `@/lib/map-pin`, because the search map draws the
 * same pin: one map, one pin, one spelling of a price.
 */

export default function HeroMap({
  points,
  className,
}: {
  points: HeroMapPoint[];
  className?: string;
}) {
  const t = useTranslations('landing.hero');
  // The tiles are asked for after the fit, never before it.
  const [fitted, setFitted] = useState(false);
  const onFitted = useCallback(() => setFitted(true), []);
  const center = useMemo<[number, number]>(() => {
    if (points.length === 0) return [50.0614, 19.9366]; // Kraków, the demo's city
    const lat = points.reduce((sum, p) => sum + p.lat, 0) / points.length;
    const lon = points.reduce((sum, p) => sum + p.lon, 0) / points.length;
    return [lat, lon];
  }, [points]);

  const bounds = useMemo<LatLngBoundsExpression | null>(() => {
    if (points.length === 0) return null;
    const lats = points.map((p) => p.lat);
    const lons = points.map((p) => p.lon);
    return [
      [Math.min(...lats), Math.min(...lons)],
      [Math.max(...lats), Math.max(...lons)],
    ];
  }, [points]);

  const icons = useMemo(
    () =>
      points.map((point, index) =>
        pricePin(point.label ?? pinLabel(point.price, priceCurrency(point.currency)), index === 0)
      ),
    [points]
  );

  return (
    // The map on the landing is a picture of where the matches are, not a
    // control: the pins carry no click, no popup and no keyboard operation.
    // Leaflet still made every pin a focusable element, so the tab walked
    // stops a visitor could not act on (WCAG 2.1.1), and `role="application"`
    // told a screen reader to hand the whole page over to the map. The map
    // is now named and hidden from the tree, and the three priced rows below
    // it carry the same prices for anyone who cannot see it.
    <div className={cn('h-full w-full', className)} role="img" aria-label={t('mapLabel')}>
      <div className="h-full w-full" aria-hidden="true">
        <MapContainer
          center={center}
          zoom={12}
          scrollWheelZoom={false}
          zoomControl={false}
          attributionControl={false}
          // The map is a picture, and the picture is hidden from the tree.
          // Leaflet makes its container focusable when the keyboard is on, and
          // a focusable element inside an aria-hidden subtree is a violation
          // of its own (axe: `aria-hidden-focus`). The pins are out of the tab
          // order for the same reason.
          keyboard={false}
          className="h-full w-full"
        >
          {/* The tiles come after the fit: a tile layer that is mounted
              before the view has settled asks for the tiles of a view the
              map abandons a moment later, and the browser cancels every one
              of them. */}
          {fitted && (
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="/api/tiles/{z}/{x}/{y}"
            />
          )}
          <FitBounds bounds={bounds} onFitted={onFitted} />
          <MapTileTheme />
          {points.map((point, index) => (
            // `keyboard={false}` keeps the pin out of the tab order.
            <Marker
              key={point.id}
              position={[point.lat, point.lon]}
              icon={icons[index]}
              keyboard={false}
              interactive={false}
            />
          ))}
        </MapContainer>
      </div>
    </div>
  );
}
