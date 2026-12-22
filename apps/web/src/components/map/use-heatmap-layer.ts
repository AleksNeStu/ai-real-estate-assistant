import { useEffect } from 'react';
import type { ExpressionSpecification, GeoJSONSource, Map as MaplibreMap } from 'maplibre-gl';

import { heatmapColorExpression } from '@/components/search/heatmap-colors';
import { heatmapFeatures } from '@/components/search/heatmap-weight';
import type { HeatmapMode, PropertyMapPoint } from '@/components/search/property-map-utils';

const SOURCE = 'listing-heat';

/**
 * The heat of the listings under their price chips.
 *
 * A theme switch replaces the whole map style and takes every added layer
 * with it, so the layer is put back whenever a style has finished loading.
 */
export function useHeatmapLayer(
  map: MaplibreMap | null,
  {
    points,
    enabled,
    mode,
    intensity,
  }: { points: PropertyMapPoint[]; enabled: boolean; mode: HeatmapMode; intensity: number }
): void {
  useEffect(() => {
    if (!map || !enabled || points.length < 2) return;

    const draw = () => {
      const data = heatmapFeatures(points, mode);
      const source = map.getSource(SOURCE) as GeoJSONSource | undefined;
      if (source) {
        source.setData(data);
        return;
      }
      map.addSource(SOURCE, { type: 'geojson', data });
      map.addLayer({
        id: SOURCE,
        type: 'heatmap',
        source: SOURCE,
        paint: {
          'heatmap-weight': ['get', 'weight'],
          'heatmap-intensity': intensity,
          'heatmap-radius': 48,
          'heatmap-opacity': 0.65,
          'heatmap-color': heatmapColorExpression(mode) as ExpressionSpecification,
        },
      });
    };

    if (map.isStyleLoaded()) draw();
    map.on('style.load', draw);

    return () => {
      map.off('style.load', draw);
      // The map may already be gone: its own unmount removes the style first.
      try {
        if (map.getLayer(SOURCE)) map.removeLayer(SOURCE);
        if (map.getSource(SOURCE)) map.removeSource(SOURCE);
      } catch {
        // Nothing left to remove.
      }
    };
  }, [map, enabled, points, mode, intensity]);
}
