'use client';

import { useEffect, useState } from 'react';
import dynamic from 'next/dynamic';
import { useLocale } from 'next-intl';
import { MapPin, Pencil } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/states';
import HeatmapLegend from '@/components/search/heatmap-legend';
import { heatmapRange } from '@/components/search/heatmap-weight';
import MapControls from '@/components/search/map-controls';
import { AreaAnalyticsCard } from '@/components/search/area-analytics-card';
import { MapShell } from '@/components/map/map-shell';
import { resolveMapProvider } from '@/lib/map-provider';
import { SearchViewModeToggle, useWideViewport } from './view-mode-toggle';
import type { SearchModel } from './use-search-query';

const MapLoading = () => <div className="h-full w-full bg-muted animate-pulse" />;

const PropertyMap = dynamic(() => import('@/components/search/property-map'), {
  ssr: false,
  loading: MapLoading,
});

const PropertyMapMaplibre = dynamic(
  () => import('@/components/search/property-map-maplibre'),
  { ssr: false, loading: MapLoading }
);

const PropertyMapboxMap = dynamic(() => import('@/components/search/property-mapbox-map'), {
  ssr: false,
  loading: MapLoading,
});

/** The map, with the area analytics above it and the page's own map buttons. */
export function MapPane({ model }: { model: SearchModel }) {
  const {
    canUseMapbox,
    drawnPolygon,
    enableDrawing,
    handlePolygonClear,
    handlePolygonDraw,
    handlePropertyClick,
    highlightedId,
    mapFilterOptions,
    mapHandle,
    mapPaneRef,
    mapPrices,
    mapboxToken,
    query,
    resultCurrency,
    results,
    setDrawnPolygon,
    setEnableDrawing,
    setHighlightedId,
    setMapFilterOptions,
    setMapHandle,
    setUseMapbox,
    shownMapPoints,
    setViewMode,
    t,
    tCommon,
    useMapbox,
    viewMode,
  } = model;
  const [expanded, setExpanded] = useState(false);
  const [mapFallback, setMapFallback] = useState(false);
  const wide = useWideViewport();
  const locale = useLocale();
  const provider = resolveMapProvider();
  const mapboxActive = canUseMapbox && (provider === 'mapbox' || useMapbox);
  const leafletActive = provider === 'leaflet' && !mapboxActive;

  // A map with nothing to draw cannot be expanded: leaving the overlay open
  // over an empty state would trap the page.
  useEffect(() => {
    if (!shownMapPoints.length) setExpanded(false);
  }, [shownMapPoints.length]);

  const toolbar =
    shownMapPoints.length && (canUseMapbox || drawnPolygon) ? (
      <div className="absolute bottom-4 left-4 z-[1000] flex items-center gap-2 rounded-lg border border-border bg-background px-2.5 py-1.5">
        {canUseMapbox ? (
          <label className="flex items-center gap-2 text-annot text-foreground">
            <input
              type="checkbox"
              checked={useMapbox}
              onChange={(e) => setUseMapbox(e.target.checked)}
              className="size-3.5 rounded border-input"
              aria-label={t('map.useMapbox')}
            />
            {t('map.enhanced')}
          </label>
        ) : null}
        {mapboxActive ? (
          <Button
            type="button"
            size="sm"
            variant={enableDrawing ? 'default' : 'outline'}
            onClick={() => {
              setEnableDrawing(!enableDrawing);
              if (enableDrawing) {
                setDrawnPolygon(null);
              }
            }}
            aria-label={enableDrawing ? t('map.disableDrawing') : t('map.enableDrawing')}
            className="h-7 text-annot"
          >
            <Pencil className="mr-1 size-3" aria-hidden="true" />
            {enableDrawing ? t('map.drawing') : t('map.drawArea')}
          </Button>
        ) : null}
        {drawnPolygon ? (
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={handlePolygonClear}
            aria-label={t('map.clearArea')}
            className="h-7 text-annot"
          >
            {t('map.clearArea')}
          </Button>
        ) : null}
      </div>
    ) : null;

  // The Mapbox map draws a legend of its own.
  const heatRange = heatmapRange(shownMapPoints, mapFilterOptions.heatmapMode);
  const heatLegend =
    mapFilterOptions.showHeatmap && !mapboxActive && !leafletActive && !mapFallback ? (
      <HeatmapLegend
        mode={mapFilterOptions.heatmapMode}
        minValue={heatRange.min}
        maxValue={heatRange.max}
        currency={resultCurrency}
        locale={locale}
        className="absolute left-4 top-4 z-[900] w-44"
      />
    ) : null;

  return (
    <section data-testid="search-map" ref={mapPaneRef} className="relative order-1 flex flex-col p-3 lg:order-3 lg:sticky lg:top-[var(--topbar-h)] lg:h-[calc(100dvh-var(--topbar-h))]">
      {!wide ? (
        <div className="mb-2 flex justify-end">
          <SearchViewModeToggle viewMode={viewMode} onChange={setViewMode} />
        </div>
      ) : null}
      {results.length > 0 ? (
        <div className="order-2 mt-3 shrink-0 lg:order-1 lg:mb-3 lg:mt-0">
          <AreaAnalyticsCard results={results} />
        </div>
      ) : null}

      {/* The map's frame sticks under the top bar and fills the rest of the
          viewport on a desktop; on a narrow screen it is a 60dvh pane with
          an Expand button that lifts the very same map into a full overlay. */}
      <MapShell
        expanded={expanded}
        onExpandedChange={setExpanded}
        title={query.trim() ? t('map.titleWithQuery', { query: query.trim() }) : t('map.title')}
        ariaLabel={t('map.aria')}
        hint={shownMapPoints.length && !heatLegend ? t('map.ctrlScrollHint') : undefined}
        testId="search-map-frame"
        className="order-1 h-[50dvh] min-h-72 lg:order-2 lg:h-auto lg:min-h-0 lg:flex-1"
        controls={
          shownMapPoints.length ? (
            <MapControls
              options={mapFilterOptions}
              onChange={setMapFilterOptions}
              currency={resultCurrency}
              prices={mapPrices}
              onZoomIn={() => mapHandle?.zoomIn()}
              onZoomOut={() => mapHandle?.zoomOut()}
              onFitBounds={() => mapHandle?.fitAll()}
              expanded={expanded}
              onToggleExpand={() => setExpanded((value) => !value)}
            />
          ) : null
        }
        footer={
          <>
            {toolbar}
            {heatLegend}
          </>
        }
      >
        {shownMapPoints.length ? (
          mapboxActive ? (
            <PropertyMapboxMap
              points={shownMapPoints}
              mapboxToken={mapboxToken}
              showHeatmap={mapFilterOptions.showHeatmap}
              heatmapIntensity={mapFilterOptions.heatmapIntensity}
              heatmapMode={mapFilterOptions.heatmapMode}
              showClusters={mapFilterOptions.showClusters}
              clusterOptions={mapFilterOptions.clusterOptions}
              enableDrawing={enableDrawing}
              onMarkerClick={handlePropertyClick}
              onPolygonDraw={handlePolygonDraw}
              onPolygonClear={handlePolygonClear}
              onReady={setMapHandle}
            />
          ) : leafletActive || mapFallback ? (
            <PropertyMap points={shownMapPoints} onReady={setMapHandle} />
          ) : (
            <PropertyMapMaplibre
              points={shownMapPoints}
              onReady={setMapHandle}
              expanded={expanded}
              showClusters={mapFilterOptions.showClusters}
              clusterOptions={mapFilterOptions.clusterOptions}
              showHeatmap={mapFilterOptions.showHeatmap}
              heatmapMode={mapFilterOptions.heatmapMode}
              heatmapIntensity={mapFilterOptions.heatmapIntensity}
              highlightedId={highlightedId}
              onHighlight={setHighlightedId}
              onUnavailable={() => setMapFallback(true)}
            />
          )
        ) : model.loading ? (
          // The search is running: an empty map would say it found nothing.
          <div
            className="h-full animate-pulse bg-muted/60"
            role="status"
            aria-label={tCommon('searching')}
            data-testid="map-searching"
          />
        ) : (
          <div className="flex h-full items-center justify-center border-b border-border bg-muted/40 px-6">
            <EmptyState
              icon={MapPin}
              title={results.length ? t('map.noMappableResults') : t('map.noResultsToMap')}
              description={
                results.length ? t('map.noMappableResultsHint') : t('map.noResultsToMapHint')
              }
              className="w-full"
            />
          </div>
        )}
      </MapShell>
    </section>
  );
}
