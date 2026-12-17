'use client';

import { useEffect, useMemo, useState } from 'react';
import { divIcon } from 'leaflet';
import { MapContainer, Marker, TileLayer, useMap } from 'react-leaflet';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';

import { MapShell } from '@/components/map/map-shell';
import { MapZoomControls } from '@/components/map/map-zoom-controls';
import { MapTileTheme } from '@/components/ui/map-tile-theme';
import {
  CtrlWheelZoom,
  ResizeSync,
  tileLayerOptions,
  useRetinaTiles,
} from '@/components/search/map-gestures';
import { pinLabel, pricePin } from '@/lib/map-pin';
import { cn } from '@/lib/utils';
import type { MapHandle } from '@/components/search/property-map-utils';
import {
  cityBounds,
  cityMarkerHtml,
  CityMapLegend,
  type CityMarketMapProps,
} from './city-market-map-shared';

/** The opt-in raster fallback (NEXT_PUBLIC_MAP_PROVIDER=leaflet). */
function cityIcon(count: number, isSelected: boolean) {
  const size = count >= 50 ? 40 : count >= 10 ? 34 : 28;
  return divIcon({
    className: '',
    html: cityMarkerHtml(count, isSelected),
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

function LeafletCityBridge({
  onReady,
  bounds,
}: {
  onReady: (handle: MapHandle | null) => void;
  bounds: [[number, number], [number, number]] | null;
}) {
  const map = useMap();
  useEffect(() => {
    onReady({
      zoomIn: () => map.zoomIn(),
      zoomOut: () => map.zoomOut(),
      fitAll: () => {
        if (bounds) map.fitBounds(bounds);
      },
    });
    return () => onReady(null);
  }, [map, onReady, bounds]);
  return null;
}

export default function CityMarketMapLeaflet({
  cities,
  selected,
  onSelect,
  salePoints,
  className,
}: CityMarketMapProps) {
  const t = useTranslations('pages.cityOverview');
  const locale = useLocale();
  const router = useRouter();
  const retina = useRetinaTiles();
  const [expanded, setExpanded] = useState(false);
  const [handle, setHandle] = useState<MapHandle | null>(null);
  const bounds = useMemo(() => cityBounds(cities), [cities]);

  const icons = useMemo(
    () =>
      new Map(
        cities.map((city) => [city.city, cityIcon(city.listingCount, city.city === selected)])
      ),
    [cities, selected]
  );

  const saleIcons = useMemo(
    () =>
      (salePoints ?? []).map((point) => ({
        point,
        icon: pricePin(pinLabel(point.price, point.currency ?? 'PLN', locale), false),
      })),
    [salePoints, locale]
  );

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
      <MapContainer
        center={[51.9, 19.2]}
        zoom={6}
        scrollWheelZoom={false}
        zoomControl={false}
        className="h-full w-full"
      >
        <TileLayer
          key={retina ? 'retina' : 'standard'}
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="/api/tiles/{z}/{x}/{y}"
          {...tileLayerOptions(retina)}
        />
        <MapTileTheme />
        <CtrlWheelZoom />
        <ResizeSync />
        <LeafletCityBridge onReady={setHandle} bounds={bounds} />
        {cities.map((city) => (
          <Marker
            key={city.city}
            position={[city.lat, city.lon]}
            icon={icons.get(city.city)}
            eventHandlers={{ click: () => onSelect(city.city) }}
          />
        ))}
        {saleIcons.map(({ point, icon }) => (
          <Marker
            key={point.id}
            position={[point.lat, point.lon]}
            icon={icon}
            eventHandlers={{ click: () => router.push(`/${locale}/property/${point.id}`) }}
          />
        ))}
      </MapContainer>
    </MapShell>
  );
}
