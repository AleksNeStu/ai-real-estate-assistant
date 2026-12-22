'use client';

import { useCallback, useState } from 'react';
import dynamic from 'next/dynamic';
import { useTranslations } from 'next-intl';

import { MapShell } from '@/components/map/map-shell';
import { MapZoomControls } from '@/components/map/map-zoom-controls';
import type { MapHandle, PropertyMapPoint } from '@/components/search/property-map-utils';
import { resolveMapProvider } from '@/lib/map-provider';

const Loading = () => <div className="h-full w-full animate-pulse bg-muted" />;

const Maplibre = dynamic(() => import('@/components/search/property-map-maplibre'), {
  ssr: false,
  loading: Loading,
});
const Leaflet = dynamic(() => import('@/components/search/property-map'), {
  ssr: false,
  loading: Loading,
});

/**
 * A map of listings for a page that has listings and no filters of its own.
 *
 * It is the search map with its frame and its toolbar: the same engine, the
 * same fallback without WebGL, the same buttons. A page passes the points.
 */
export function ListingMap({
  points,
  title,
  className,
  testId = 'listing-map-frame',
}: {
  points: PropertyMapPoint[];
  title: string;
  className?: string;
  testId?: string;
}) {
  const t = useTranslations('search');
  const [handle, setHandle] = useState<MapHandle | null>(null);
  const [expanded, setExpanded] = useState(false);
  const [fallback, setFallback] = useState(false);
  const onUnavailable = useCallback(() => setFallback(true), []);
  const raster = fallback || resolveMapProvider() === 'leaflet';

  return (
    <MapShell
      expanded={expanded}
      onExpandedChange={setExpanded}
      title={title}
      ariaLabel={t('map.aria')}
      testId={testId}
      className={className}
      controls={
        <MapZoomControls
          testIdPrefix="listing-map"
          onZoomIn={() => handle?.zoomIn()}
          onZoomOut={() => handle?.zoomOut()}
          onFitAll={() => handle?.fitAll()}
          expanded={expanded}
          onToggleExpand={() => setExpanded((value) => !value)}
        />
      }
    >
      {raster ? (
        <Leaflet points={points} onReady={setHandle} className="h-full" />
      ) : (
        <Maplibre
          points={points}
          onReady={setHandle}
          expanded={expanded}
          onUnavailable={onUnavailable}
        />
      )}
    </MapShell>
  );
}
