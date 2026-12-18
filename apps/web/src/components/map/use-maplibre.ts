'use client';

import { useEffect, useRef, useState, type RefObject } from 'react';
import maplibregl, { type Map as MaplibreMap } from 'maplibre-gl';

import {
  OPENFREEMAP_ATTRIBUTION,
  OPENFREEMAP_STYLE_DARK,
  OPENFREEMAP_STYLE_LIGHT,
} from '@/lib/map-provider';

export type MapTheme = 'light' | 'dark';

function readTheme(): MapTheme {
  if (typeof document === 'undefined') return 'light';
  return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
}

/** The page's theme, watched on the document element. */
export function useDocumentTheme(): MapTheme {
  const [theme, setTheme] = useState<MapTheme>('light');

  useEffect(() => {
    const root = document.documentElement;
    const apply = () => setTheme(root.classList.contains('dark') ? 'dark' : 'light');
    apply();
    const observer = new MutationObserver(apply);
    observer.observe(root, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }, []);

  return theme;
}

export interface UseMaplibreOptions {
  /** Where the map opens, [longitude, latitude]. */
  center: [number, number];
  zoom: number;
  /** In expanded mode the map owns the wheel and one-finger drag. */
  expanded: boolean;
  maxZoom?: number;
}

/**
 * One MapLibre map bound to a container ref.
 *
 * - The map keeps the free OpenFreeMap light style or the local dark style
 *   and swaps styles when the page theme changes.
 * - Normal mode uses `cooperativeGestures`: the page keeps the wheel and a
 *   one-finger touch, Ctrl/⌘ + wheel and trackpad pinch zoom the map around
 *   the pointer, and a two-finger touch pans and zooms. Expanded mode turns
 *   cooperative gestures off so the wheel and drag operate the map.
 * - A ResizeObserver tells the map to re-measure whenever its container
 *   changes size - crossing the `lg` breakpoint, opening expanded mode, or
 *   the pane being resized.
 */
function supportsWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(canvas.getContext('webgl2') || canvas.getContext('webgl'));
  } catch {
    return false;
  }
}

export function useMaplibreMap(
  containerRef: RefObject<HTMLDivElement | null>,
  { center, zoom, expanded, maxZoom = 19 }: UseMaplibreOptions
) {
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  const theme = useDocumentTheme();
  const initial = useRef({ center, zoom, maxZoom });

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    // Without WebGL MapLibre throws on construction and takes the whole route
    // to the error boundary. Tell the caller instead so it can draw the
    // raster map, which needs no GL context.
    if (!supportsWebGL()) {
      setUnavailable(true);
      return;
    }

    let instance: MaplibreMap;
    try {
      instance = new maplibregl.Map({
        container,
        style: readTheme() === 'dark' ? OPENFREEMAP_STYLE_DARK : OPENFREEMAP_STYLE_LIGHT,
        center: initial.current.center,
        zoom: initial.current.zoom,
        maxZoom: initial.current.maxZoom,
        attributionControl: false,
        cooperativeGestures: true,
        dragRotate: false,
        pitchWithRotate: false,
        touchPitch: false,
      });
      instance.addControl(
        new maplibregl.AttributionControl({
          compact: true,
          customAttribution: OPENFREEMAP_ATTRIBUTION,
        }),
        'bottom-right'
      );
    } catch {
      setUnavailable(true);
      return;
    }
    setMap(instance);

    const observer = new ResizeObserver(() => {
      instance.resize();
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      setMap(null);
      instance.remove();
    };
    // The map is created once for the life of the component; later changes
    // of points or theme are applied by the caller's own effects.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!map) return;
    map.setStyle(theme === 'dark' ? OPENFREEMAP_STYLE_DARK : OPENFREEMAP_STYLE_LIGHT);
  }, [map, theme]);

  useEffect(() => {
    if (!map) return;
    try {
      if (expanded) map.cooperativeGestures.disable();
      else map.cooperativeGestures.enable();
    } catch {
      // An older MapLibre build without the handler: the map still zooms with
      // the toolbar's buttons.
    }
  }, [map, expanded]);

  return { map, theme, unavailable };
}
