'use client';

import { MapPin, Pencil } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/states';
import MapControls from '@/components/search/map-controls';
import { AreaAnalyticsCard } from '@/components/search/area-analytics-card';

const PropertyMap = dynamic(() => import('@/components/search/property-map'), {
  ssr: false,
  loading: () => <div className="h-105 w-full bg-muted animate-pulse" />,
});

const PropertyMapboxMap = dynamic(() => import('@/components/search/property-mapbox-map'), {
  ssr: false,
  loading: () => <div className="h-105 w-full bg-muted animate-pulse" />,
});

import dynamic from 'next/dynamic';
import type { SearchModel } from './use-search-query';

/** The map, with the area analytics over it and the page's own map buttons. */
export function MapPane({ model }: { model: SearchModel }) {
  const {
    canUseMapbox,
    drawnPolygon,
    enableDrawing,
    handlePolygonClear,
    handlePolygonDraw,
    handlePropertyClick,
    mapFilterOptions,
    mapHandle,
    mapPaneRef,
    mapPrices,
    mapboxToken,
    resultCurrency,
    results,
    setDrawnPolygon,
    setEnableDrawing,
    setMapFilterOptions,
    setMapHandle,
    setUseMapbox,
    shownMapPoints,
    t,
    useMapbox,
  } = model;
  return (
    <section data-testid="search-map" ref={mapPaneRef} className="relative order-3">
      {/* The pane sticks under the top bar, which is sticky itself: a pane
          that stuck to the top of the window would slide behind the bar. */}
      <div className="lg:sticky lg:top-[var(--topbar-h)]">
        {shownMapPoints.length ? (
          <>
            {useMapbox && canUseMapbox ? (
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
            ) : (
              <PropertyMap points={shownMapPoints} onReady={setMapHandle} />
            )}
            {/* One set of zoom and fit buttons for both maps, and they
                    call the map that is drawing. */}
            <MapControls
              options={mapFilterOptions}
              onChange={setMapFilterOptions}
              currency={resultCurrency}
              prices={mapPrices}
              onZoomIn={() => mapHandle?.zoomIn()}
              onZoomOut={() => mapHandle?.zoomOut()}
              onFitBounds={() => mapHandle?.fitAll()}
              className="z-[1000]"
            />
          </>
        ) : (
          <div className="flex h-105 items-center justify-center border-b border-border bg-muted/40 px-6">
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

        {results.length > 0 ? <AreaAnalyticsCard results={results} /> : null}

        {/* The map's own toolbar stands at the bottom: the area card holds
                the top-left corner and the zoom buttons the top-right, and at
                390px a third box in the top row covered the card. */}
        {shownMapPoints.length && (canUseMapbox || drawnPolygon) ? (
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
            {useMapbox ? (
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
        ) : null}
      </div>
    </section>
  );
}
