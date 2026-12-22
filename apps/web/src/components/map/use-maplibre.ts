'use client';

import { useCallback, useEffect, useRef, useState, type RefObject } from 'react';
import { useLocale } from 'next-intl';
import maplibregl, { type Map as MaplibreMap } from 'maplibre-gl';

import { OPENFREEMAP_STYLE_DARK, OPENFREEMAP_STYLE_LIGHT } from '@/lib/map-provider';

export type MapTheme = 'light' | 'dark';

function readTheme(): MapTheme {
  if (typeof document === 'undefined') return 'light';
  return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
}

/** The page's theme, watched on the document element. */
export function useDocumentTheme(): MapTheme {
  const [theme, setTheme] = useState<MapTheme>(readTheme);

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

/** [[west, south], [east, north]] - the box a map opens on. */
export type LngLatBox = [[number, number], [number, number]];

/** The latitude-first bounds of the point helpers, as MapLibre wants them. */
export function toLngLatBox(bounds: [[number, number], [number, number]] | null): LngLatBox | null {
  if (!bounds) return null;
  const [[minLat, minLon], [maxLat, maxLon]] = bounds;
  return [
    [minLon, minLat],
    [maxLon, maxLat],
  ];
}

/**
 * The room a fit leaves around the points.
 *
 * A price chip is 96px wide and centred on its listing, so a listing that
 * lands closer than half a chip to the edge is cut. The top carries the
 * legend or the hint and the right side the toolbar. A narrow map gives up the toolbar's share first.
 */
export function fitPadding(width: number, height: number) {
  const side = Math.min(60, Math.floor(width / 5));
  return {
    top: Math.min(64, Math.floor(height / 6)),
    bottom: Math.min(44, Math.floor(height / 6)),
    left: side,
    right: Math.min(100, Math.floor(width / 4)),
  };
}

function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

/**
 * Names the places in the reader's language where the map data knows them.
 *
 * The styles print the English name of everything; on the Polish page Warsaw
 * was a city in the "Masovian Voivodeship". A place without a name in that
 * language keeps the one the style gives it.
 */
export function localiseLabels(map: MaplibreMap, locale: string): void {
  if (locale === 'en') return;
  const key = `name:${locale}`;
  for (const layer of map.getStyle()?.layers ?? []) {
    if (layer.type !== 'symbol') continue;
    const field = layer.layout?.['text-field'];
    if (!field || !JSON.stringify(field).includes('name_en')) continue;
    map.setLayoutProperty(layer.id, 'text-field', ['case', ['has', key], ['get', key], field]);
  }
}

export interface UseMaplibreOptions {
  /** Where the map opens, [longitude, latitude]. */
  center: [number, number];
  zoom: number;
  /** In expanded mode the map owns the wheel and one-finger drag. */
  expanded: boolean;
  maxZoom?: number;
  /**
   * What the map shows. The map opens on it, returns to it when it changes,
   * and fits it again whenever the container changes size - until the visitor
   * moves the map, which makes the view theirs.
   */
  bounds?: LngLatBox | null;
  /** The closest a fit may zoom in. */
  fitMaxZoom?: number;
  /** Travel to a new `bounds` instead of jumping (off under reduced motion). */
  animate?: boolean;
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
 *   the pane being resized - and the view is fitted again. Without the
 *   second half a container that was briefly taller than the world (a
 *   full-page capture does that) pushed the centre to the equator, and the
 *   map of Poland stayed on the Congo.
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
  {
    center,
    zoom,
    expanded,
    maxZoom = 19,
    bounds = null,
    fitMaxZoom = 15,
    animate = false,
  }: UseMaplibreOptions
) {
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  const theme = useDocumentTheme();
  const initial = useRef({ center, zoom, maxZoom });
  const styleTheme = useRef<MapTheme | null>(null);
  // The locale is a part of the address: another one is another page.
  const language = useRef(useLocale());

  // The view the map returns to, readable from the observer and the buttons.
  const view = useRef({ bounds, fitMaxZoom });
  /** True once the visitor has moved the map: a resize no longer moves it. */
  const moved = useRef(false);

  const fit = useCallback((instance: MaplibreMap, travel: boolean) => {
    const target = view.current;
    if (!target.bounds) return;
    const container = instance.getContainer();
    instance.fitBounds(target.bounds, {
      padding: fitPadding(container.clientWidth, container.clientHeight),
      maxZoom: target.fitMaxZoom,
      animate: travel && !prefersReducedMotion(),
      duration: 400,
    });
  }, []);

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
    const opening = readTheme();
    try {
      instance = new maplibregl.Map({
        container,
        style: opening === 'dark' ? OPENFREEMAP_STYLE_DARK : OPENFREEMAP_STYLE_LIGHT,
        center: initial.current.center,
        zoom: initial.current.zoom,
        maxZoom: initial.current.maxZoom,
        // The sources name OpenFreeMap, OpenMapTiles and OpenStreetMap; the
        // control folds itself on a narrow map.
        attributionControl: {},
        cooperativeGestures: true,
        dragRotate: false,
        pitchWithRotate: false,
        touchPitch: false,
      });
    } catch {
      setUnavailable(true);
      return;
    }
    styleTheme.current = opening;
    moved.current = false;
    // Only a gesture carries the browser's event; a fit and a button do not.
    instance.on('movestart', (event) => {
      if ((event as { originalEvent?: unknown }).originalEvent) moved.current = true;
    });
    instance.on('style.load', () => localiseLabels(instance, language.current));
    setMap(instance);

    const observer = new ResizeObserver(() => {
      instance.resize();
      if (!moved.current) fit(instance, false);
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
    if (!map || styleTheme.current === theme) return;
    styleTheme.current = theme;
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

  // A new box is a new question: the view follows it even after a gesture.
  const boundsKey = bounds ? bounds.flat().join(',') : '';
  const fittedOnce = useRef(false);
  useEffect(() => {
    view.current = { bounds, fitMaxZoom };
    if (!map || !boundsKey) return;
    moved.current = false;
    fit(map, animate && fittedOnce.current);
    fittedOnce.current = true;
    // `boundsKey` is `bounds` by value: a caller may hand over a new array
    // with the same corners on every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, boundsKey, fitMaxZoom, animate, fit]);

  /** The toolbar's three buttons. Zooming is the visitor moving the map. */
  const zoomIn = useCallback(() => {
    moved.current = true;
    map?.zoomIn();
  }, [map]);
  const zoomOut = useCallback(() => {
    moved.current = true;
    map?.zoomOut();
  }, [map]);
  const fitAll = useCallback(() => {
    if (!map) return;
    moved.current = false;
    fit(map, true);
  }, [map, fit]);

  return { map, theme, unavailable, zoomIn, zoomOut, fitAll };
}
