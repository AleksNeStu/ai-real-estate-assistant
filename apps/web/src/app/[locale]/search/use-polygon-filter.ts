'use client';

import { useState, useMemo, useCallback, useEffect } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { warn } from '@/lib/logger';
import type { PolygonCoordinates } from '@/components/search/geo-draw-control';
import {
  validatePolygon,
  serializePolygonToUrl,
  deserializePolygonFromUrl,
} from '@/lib/geo-validation';
import type { PropertyMapPoint } from '@/components/search/property-map-utils';

/**
 * Whether a point lies inside a ring of [lon, lat] pairs (ray casting).
 *
 * A ring of fewer than three corners is not an area, so it keeps the point.
 */
export function pointInRing(
  point: { lon: number; lat: number },
  ring: number[][] | undefined
): boolean {
  if (!ring || ring.length < 3) return true;
  let inside = false;
  const x = point.lon;
  const y = point.lat;
  // `j` trails `i` by one corner; both advance every step.
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) {
      inside = !inside;
    }
  }
  return inside;
}

/** The area the visitor drew on the map, kept in the URL, and the points inside it. */
export function usePolygonFilter(filteredMapPoints: PropertyMapPoint[]) {
  const searchParams = useSearchParams();
  const router = useRouter();
  const t = useTranslations('search');

  const [enableDrawing, setEnableDrawing] = useState(false);
  const [drawnPolygon, setDrawnPolygon] = useState<PolygonCoordinates[] | null>(null);

  // Handlers for polygon drawing
  const handlePolygonDraw = useCallback(
    (coordinates: PolygonCoordinates[]) => {
      // Validate polygon
      const validation = validatePolygon(coordinates);
      if (!validation.valid) {
        warn(t('errors.invalidPolygon'), { error: validation.error });
        // Still set the polygon but log the issue
        // In production, you might want to show a toast notification
      }

      setDrawnPolygon(coordinates);
      setEnableDrawing(false);

      // Persist to URL
      const params = new URLSearchParams(searchParams.toString());
      if (coordinates[0]) {
        params.set('polygon', serializePolygonToUrl(coordinates[0]));
        router.replace(`?${params.toString()}`, { scroll: false });
      }
    },
    [searchParams, router, t]
  );

  const handlePolygonClear = useCallback(() => {
    setDrawnPolygon(null);
    setEnableDrawing(false);

    // Remove from URL
    const params = new URLSearchParams(searchParams.toString());
    params.delete('polygon');
    const newUrl = params.toString() ? `?${params.toString()}` : '';
    router.replace(newUrl || window.location.pathname, { scroll: false });
  }, [searchParams, router]);

  // Restore polygon from URL on mount
  useEffect(() => {
    const polygonParam = searchParams.get('polygon');
    if (polygonParam && !drawnPolygon) {
      const coords = deserializePolygonFromUrl(polygonParam);
      if (coords) {
        const validation = validatePolygon(coords);
        if (validation.valid) {
          setDrawnPolygon(coords);
        }
      }
    }
  }, [searchParams]); // eslint-disable-line react-hooks/exhaustive-deps
  // Only run on mount - drawnPolygon intentionally excluded to prevent loops

  // Filter points by drawn polygon
  const filteredByPolygon = useMemo(() => {
    if (!drawnPolygon || drawnPolygon.length === 0) return filteredMapPoints;

    // The first ring is the outline the visitor drew.
    const ring = drawnPolygon[0];
    return filteredMapPoints.filter((point) => pointInRing(point, ring));
  }, [filteredMapPoints, drawnPolygon]);

  return {
    enableDrawing,
    setEnableDrawing,
    drawnPolygon,
    setDrawnPolygon,
    handlePolygonDraw,
    handlePolygonClear,
    filteredByPolygon,
  };
}
