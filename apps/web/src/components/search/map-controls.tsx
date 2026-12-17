'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Layers, Thermometer, MapPin, ZoomIn, ZoomOut, Filter, X, Maximize2, Minimize2 } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { formatCompactPrice, priceCurrency } from '@/lib/format';

import type { HeatmapMode } from './property-map-utils';

export interface ClusterOptions {
  cellSizePx: number;
  maxZoomForClustering: number;
}

export const DEFAULT_CLUSTER_OPTIONS: ClusterOptions = {
  cellSizePx: 60,
  maxZoomForClustering: 15,
};

/** A number rounded to two significant digits: 412 345 -> 410 000. */
function roundTwoDigits(value: number): number {
  if (value <= 0) return 0;
  const magnitude = Math.pow(10, Math.floor(Math.log10(value)) - 1);
  return Math.round(value / magnitude) * magnitude;
}

/**
 * The price bands of the map's filter, cut from the prices on the map.
 *
 * The bands used to be fixed at 300k / 600k / 1M: a search of rents put
 * every listing in the first band and a search of villas in none. The cuts
 * are now the thirds of the prices the search returned, rounded to two
 * digits. Fewer than three different prices give no bands at all.
 */
export function priceBands(prices: number[]): [number, number][] {
  const sorted = [...new Set(prices.filter((p) => Number.isFinite(p) && p > 0))].sort(
    (a, b) => a - b
  );
  if (sorted.length < 3) return [];
  const at = (fraction: number) => sorted[Math.floor((sorted.length - 1) * fraction)];
  const low = roundTwoDigits(at(1 / 3));
  const high = roundTwoDigits(at(2 / 3));
  const top = sorted[sorted.length - 1];
  if (!(low > 0) || !(high > low)) return [];
  return [
    [0, low],
    [low, high],
    [high, top],
  ];
}

export interface MapFilterOptions {
  showHeatmap: boolean;
  heatmapIntensity: number;
  heatmapMode: HeatmapMode;
  showClusters: boolean;
  clusterOptions: ClusterOptions;
  priceRange?: [number, number];
  propertyType?: string;
}

interface MapControlsProps {
  options: MapFilterOptions;
  onChange: (options: MapFilterOptions) => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFitBounds: () => void;
  /** The currency the listings are priced in - the bands speak in it. */
  currency?: string;
  /** The prices on the map; the price bands are cut from them. */
  prices?: number[];
  /** True while the map fills the window. */
  expanded?: boolean;
  onToggleExpand?: () => void;
  className?: string;
}

export default function MapControls({
  options,
  onChange,
  onZoomIn,
  onZoomOut,
  onFitBounds,
  currency,
  prices = [],
  expanded = false,
  onToggleExpand,
  className = '',
}: MapControlsProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);
  const t = useTranslations('search.mapControls');
  const tSearch = useTranslations('search');
  const tTypes = useTranslations('search.propertyTypes');
  const tFilters = useTranslations('search.filters');
  const locale = useLocale();

  /**
   * The bands used to print a dollar sign, so a Polish market was filtered
   * by dollars. The amounts are now the listing currency.
   */
  const amount = (value: number): string =>
    formatCompactPrice(value, priceCurrency(currency), locale);
  const bands = priceBands(prices);

  return (
    <div
      className={`absolute top-4 right-4 z-10 flex flex-col gap-2 ${className}`}
      role="group"
      aria-label={t('controls')}
    >
      {/* Basic zoom controls */}
      <div className="flex flex-col rounded-lg border border-border bg-background shadow-sm">
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={onZoomIn}
          className="rounded-b-none"
          aria-label={t('zoomIn')}
          title={t('zoomIn')}
        >
          <ZoomIn className="h-4 w-4" aria-hidden="true" />
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={onZoomOut}
          className="rounded-t-none"
          aria-label={t('zoomOut')}
          title={t('zoomOut')}
        >
          <ZoomOut className="h-4 w-4" aria-hidden="true" />
        </Button>
      </div>

      {/* Fit bounds */}
      <Button
        type="button"
        variant="outline"
        size="icon"
        onClick={onFitBounds}
        className="bg-background shadow-sm"
        aria-label={t('fitBounds')}
        title={t('fitAll')}
      >
        <MapPin className="h-4 w-4" aria-hidden="true" />
      </Button>

      {onToggleExpand ? (
        <Button
          type="button"
          variant="outline"
          size="icon"
          onClick={onToggleExpand}
          className="bg-background shadow-sm"
          aria-label={expanded ? tSearch('map.collapse') : tSearch('map.expand')}
          aria-pressed={expanded}
          title={expanded ? tSearch('map.collapse') : tSearch('map.expand')}
          data-testid="map-expand-toggle"
        >
          {expanded ? (
            <Minimize2 className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Maximize2 className="h-4 w-4" aria-hidden="true" />
          )}
        </Button>
      ) : null}

      {/* Advanced filters toggle */}
      <Button
        type="button"
        variant="outline"
        size="icon"
        onClick={() => setShowAdvanced(!showAdvanced)}
        className="bg-background shadow-sm"
        aria-label={t('toggleFilters')}
        aria-pressed={showAdvanced}
        title={t('mapFilters')}
      >
        {showAdvanced ? (
          <X className="h-4 w-4" aria-hidden="true" />
        ) : (
          <Filter className="h-4 w-4" aria-hidden="true" />
        )}
      </Button>

      {/* Advanced controls panel */}
      {showAdvanced && (
        <div
          className="rounded-lg border border-border bg-background shadow-sm p-3 w-56 space-y-3"
          role="dialog"
          aria-label={t('mapFilters')}
        >
          <div className="flex items-center gap-2 font-semibold text-app">
            <Layers className="h-4 w-4" aria-hidden="true" />
            {t('mapOptions')}
          </div>

          {/* Heatmap toggle */}
          <label className="flex items-center justify-between cursor-pointer">
            <span className="text-app flex items-center gap-2">
              <Thermometer className="h-4 w-4" aria-hidden="true" />
              {t('heatmap')}
            </span>
            <input
              type="checkbox"
              checked={options.showHeatmap}
              onChange={(e) => onChange({ ...options, showHeatmap: e.target.checked })}
              className="w-4 h-4 rounded border-border"
              aria-label={t('toggleHeatmap')}
            />
          </label>

          {/* Heatmap mode selector */}
          {options.showHeatmap && (
            <div className="space-y-1 pl-6">
              <label htmlFor="heatmap-mode" className="text-annot text-muted-foreground">
                {t('mode')}
              </label>
              <select
                id="heatmap-mode"
                value={options.heatmapMode || 'density'}
                onChange={(e) =>
                  onChange({ ...options, heatmapMode: e.target.value as HeatmapMode })
                }
                className="w-full text-app rounded border border-input bg-background px-2 py-1 focus-visible:outline-2 focus-visible:outline-ring"
                aria-label={t('heatmapMode')}
              >
                <option value="density">{t('density')}</option>
                <option value="price">{t('price')}</option>
                <option value="price_per_sqm">{t('pricePerSqm')}</option>
                <option value="yield">{t('yield')}</option>
              </select>
            </div>
          )}

          {/* Heatmap intensity */}
          {options.showHeatmap && (
            <div className="space-y-1 pl-6">
              <label htmlFor="heatmap-intensity" className="text-annot text-muted-foreground">
                {t('intensity', { value: options.heatmapIntensity })}
              </label>
              <input
                id="heatmap-intensity"
                type="range"
                min="0.1"
                max="3"
                step="0.1"
                value={options.heatmapIntensity}
                onChange={(e) =>
                  onChange({ ...options, heatmapIntensity: parseFloat(e.target.value) })
                }
                className="w-full h-2 bg-muted rounded-lg appearance-none cursor-pointer"
                aria-label={t('heatmapIntensity')}
              />
            </div>
          )}

          {/* Clusters toggle */}
          <label className="flex items-center justify-between cursor-pointer">
            <span className="text-app">{t('clusters')}</span>
            <input
              type="checkbox"
              checked={options.showClusters}
              onChange={(e) => onChange({ ...options, showClusters: e.target.checked })}
              className="w-4 h-4 rounded border-border"
              aria-label={t('toggleClusters')}
            />
          </label>

          {/* Cluster settings - shown when clusters enabled */}
          {options.showClusters && (
            <div className="space-y-2 pl-6">
              {/* Cluster size slider */}
              <div className="space-y-1">
                <label htmlFor="cluster-size" className="text-annot text-muted-foreground">
                  {t('clusterSizeValue', {
                    size: options.clusterOptions?.cellSizePx ?? DEFAULT_CLUSTER_OPTIONS.cellSizePx,
                  })}
                </label>
                <input
                  id="cluster-size"
                  type="range"
                  min="20"
                  max="100"
                  step="5"
                  value={options.clusterOptions?.cellSizePx ?? DEFAULT_CLUSTER_OPTIONS.cellSizePx}
                  onChange={(e) =>
                    onChange({
                      ...options,
                      clusterOptions: {
                        ...(options.clusterOptions ?? DEFAULT_CLUSTER_OPTIONS),
                        cellSizePx: parseInt(e.target.value),
                      },
                    })
                  }
                  className="w-full h-2 bg-muted rounded-lg appearance-none cursor-pointer"
                  aria-label={t('clusterSize')}
                />
              </div>

              {/* Max zoom for clustering slider */}
              <div className="space-y-1">
                <label htmlFor="cluster-max-zoom" className="text-annot text-muted-foreground">
                  {t('maxZoomValue', {
                    zoom:
                      options.clusterOptions?.maxZoomForClustering ??
                      DEFAULT_CLUSTER_OPTIONS.maxZoomForClustering,
                  })}
                </label>
                <input
                  id="cluster-max-zoom"
                  type="range"
                  min="12"
                  max="18"
                  step="1"
                  value={
                    options.clusterOptions?.maxZoomForClustering ??
                    DEFAULT_CLUSTER_OPTIONS.maxZoomForClustering
                  }
                  onChange={(e) =>
                    onChange({
                      ...options,
                      clusterOptions: {
                        ...(options.clusterOptions ?? DEFAULT_CLUSTER_OPTIONS),
                        maxZoomForClustering: parseInt(e.target.value),
                      },
                    })
                  }
                  className="w-full h-2 bg-muted rounded-lg appearance-none cursor-pointer"
                  aria-label={t('maxZoom')}
                />
              </div>
            </div>
          )}

          {/* Quick filters */}
          <div className="space-y-2 pt-2 border-t">
            <div className="text-annot font-medium text-muted-foreground">{t('priceFilter')}</div>
            <div className="grid grid-cols-2 gap-2">
              {bands.map(([from, to], index) => {
                const label =
                  index === 0
                    ? t('under300k', { amount: amount(to) })
                    : t('range300k600k', { from: amount(from), to: amount(to) });
                const aria =
                  index === 0
                    ? t('filterUnder300k', { amount: amount(to) })
                    : t('filter300k600k', { from: amount(from), to: amount(to) });
                const active = options.priceRange?.[0] === from && options.priceRange?.[1] === to;
                return (
                  <Button
                    key={`${from}-${to}`}
                    type="button"
                    variant={active ? 'secondary' : 'outline'}
                    size="sm"
                    onClick={() => onChange({ ...options, priceRange: [from, to] })}
                    className="h-auto px-2 py-1 font-mono text-annot font-normal"
                    aria-label={aria}
                    aria-pressed={active}
                  >
                    {label}
                  </Button>
                );
              })}
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => onChange({ ...options, priceRange: undefined })}
                className="h-auto px-2 py-1 text-annot font-normal"
                aria-label={tSearch('clearPriceFilter')}
              >
                {t('allPrices')}
              </Button>
            </div>
          </div>

          {/* Property type filter */}
          <div className="space-y-2 pt-2 border-t">
            <div className="text-annot font-medium text-muted-foreground">
              {tFilters('propertyType')}
            </div>
            <select
              value={options.propertyType || ''}
              onChange={(e) => onChange({ ...options, propertyType: e.target.value || undefined })}
              className="w-full text-app rounded border border-input bg-background px-2 py-1 focus-visible:outline-2 focus-visible:outline-ring"
              aria-label={tSearch('filterByPropertyType')}
            >
              <option value="">{t('allTypes')}</option>
              <option value="apartment">{tTypes('apartment')}</option>
              <option value="house">{tTypes('house')}</option>
              <option value="studio">{tTypes('studio')}</option>
              <option value="loft">{tTypes('loft')}</option>
              <option value="townhouse">{tTypes('townhouse')}</option>
            </select>
          </div>

          {/* Reset button */}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() =>
              onChange({
                showHeatmap: false,
                heatmapIntensity: 1,
                heatmapMode: 'density',
                showClusters: true,
                clusterOptions: DEFAULT_CLUSTER_OPTIONS,
                priceRange: undefined,
                propertyType: undefined,
              })
            }
            className="h-auto w-full border-destructive px-2 py-1 text-annot font-normal text-destructive hover:bg-destructive/10"
            aria-label={t('resetFilters')}
          >
            {t('resetAll')}
          </Button>
        </div>
      )}
    </div>
  );
}
