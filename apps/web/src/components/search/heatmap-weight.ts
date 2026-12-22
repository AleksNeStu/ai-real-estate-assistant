import type { FeatureCollection, Point } from 'geojson';

import type { HeatmapMode, PropertyMapPoint } from './property-map-utils';

/** The figure a mode paints, or undefined when the listing does not carry it. */
export function heatmapValue(point: PropertyMapPoint, mode: HeatmapMode): number | undefined {
  if (mode === 'price') return point.price;
  if (mode === 'price_per_sqm') return point.price_per_sqm;
  return undefined;
}

/** The lowest and the highest figure on the map: what the legend prints. */
export function heatmapRange(
  points: PropertyMapPoint[],
  mode: HeatmapMode
): { min?: number; max?: number } {
  const values = points
    .map((point) => heatmapValue(point, mode))
    .filter((value): value is number => typeof value === 'number' && Number.isFinite(value));
  if (!values.length) return {};
  return { min: Math.min(...values), max: Math.max(...values) };
}

/**
 * The weight of one listing, 0..1.
 *
 * Density counts every listing once. The two price modes place a listing
 * between the cheapest and the dearest on the map, so the ramp spreads over
 * the listings at hand: a fixed ceiling painted a whole Polish city as "the
 * maximum". A listing without the figure weighs nothing.
 */
export function heatmapWeight(
  point: PropertyMapPoint,
  mode: HeatmapMode,
  range: { min?: number; max?: number }
): number {
  if (mode === 'density') return 1;
  const value = heatmapValue(point, mode);
  if (value === undefined || range.min === undefined || range.max === undefined) return 0;
  if (range.max === range.min) return 0.5;
  return 0.1 + (0.9 * (value - range.min)) / (range.max - range.min);
}

/** The listings as the features a heatmap source reads. */
export function heatmapFeatures(
  points: PropertyMapPoint[],
  mode: HeatmapMode
): FeatureCollection<Point, { weight: number }> {
  const range = heatmapRange(points, mode);
  return {
    type: 'FeatureCollection',
    features: points.map((point) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [point.lon, point.lat] },
      properties: { weight: heatmapWeight(point, mode, range) },
    })),
  };
}
