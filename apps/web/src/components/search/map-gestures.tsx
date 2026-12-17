'use client';

import { useEffect, useState } from 'react';
import { useMap } from 'react-leaflet';

/**
 * The map's answer to the wheel and to the browser's own zoom.
 *
 * Three small components, all children of Leaflet's `MapContainer` because
 * that is where the map instance lives. None of them draws anything.
 *
 * - `CtrlWheelZoom` — plain wheel scrolls the page, as it always did; with
 *   Ctrl (⌘ on a Mac) held the wheel zooms the map around the pointer. The
 *   browser's own Ctrl+wheel page zoom is suppressed over the map only. A
 *   trackpad pinch arrives as a wheel event with `ctrlKey` set, so the native
 *   gesture zooms the map too.
 * - `ResizeSync` — the pane changes size without the window changing size
 *   (the map appears when the view switches, the layout crosses the `lg`
 *   breakpoint, the context pane opens), and Leaflet only listens to the
 *   window's resize. The observer tells the map to re-measure itself, which
 *   is also what makes it ask for the tiles of the new size.
 * - `useRetinaTiles` — whether the screen wants the sharper raster. Leaflet's
 *   own `detectRetina` decides once, when the library loads; the browser zoom
 *   (Ctrl + "+" / "−") changes the device pixel ratio afterwards, so the flag
 *   has to be read live and the tile layer rebuilt when it flips.
 */

/** The tile side of the raster tile server, in CSS pixels. */
export const TILE_SIZE = 256;
/** The highest zoom the tile proxy serves (its route accepts 0–19). */
export const TILE_MAX_SERVER_ZOOM = 19;

/**
 * Whether the current device pixel ratio deserves the doubled tiles.
 *
 * `matchMedia('(resolution: Xdppx)')` is true only while the ratio is still
 * X; the change event fires the moment browser zoom or a window moved to a
 * screen of another density changes it. The query is then re-armed with the
 * new value.
 */
export function useRetinaTiles(): boolean {
  const [retina, setRetina] = useState(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false;
    return (window.devicePixelRatio || 1) > 1;
  });

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    let media: MediaQueryList | null = null;

    // Re-armed on every change: the query matches the ratio that was just
    // read, so it stops matching the moment the ratio moves again.
    const listen = () => {
      media?.removeEventListener('change', listen);
      const dpr = window.devicePixelRatio || 1;
      setRetina(dpr > 1);
      media = window.matchMedia(`(resolution: ${dpr}dppx)`);
      media.addEventListener('change', listen);
    };

    listen();
    return () => {
      media?.removeEventListener('change', listen);
    };
  }, []);

  return retina;
}

/**
 * The options of a tile layer for the given density.
 *
 * On a retina screen one 256px tile of the next zoom is drawn as four 128px
 * tiles, which is what Leaflet's own `detectRetina` does: halve the tile
 * size, raise the zoom the URL names by one, lower the layer's maximum zoom
 * by one so the highest tile still asked for is the server's maximum.
 */
export function tileLayerOptions(retina: boolean) {
  return retina
    ? { tileSize: TILE_SIZE / 2, zoomOffset: 1, maxZoom: TILE_MAX_SERVER_ZOOM - 1 }
    : { tileSize: TILE_SIZE, zoomOffset: 0, maxZoom: TILE_MAX_SERVER_ZOOM };
}

/**
 * Ctrl/⌘ + wheel zooms the map around the pointer; a plain wheel scrolls the
 * page.
 *
 * The listener is attached by hand with `passive: false`: React's own wheel
 * listeners are passive, and a passive listener cannot call `preventDefault`,
 * which is what stops the browser from zooming the whole page instead.
 */
export function CtrlWheelZoom() {
  const map = useMap();

  useEffect(() => {
    if (typeof map.getContainer !== 'function') return;
    if (typeof map.mouseEventToContainerPoint !== 'function') return;
    if (typeof map.setZoomAround !== 'function') return;

    const container = map.getContainer();
    const onWheel = (event: WheelEvent) => {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      const step = event.deltaY < 0 ? 1 : -1;
      map.setZoomAround(
        map.mouseEventToContainerPoint(event),
        map.getZoom() + step,
        { animate: false }
      );
    };

    container.addEventListener('wheel', onWheel, { passive: false });
    return () => container.removeEventListener('wheel', onWheel);
  }, [map]);

  return null;
}

/** Tells the map to re-measure its container whenever the container changes size. */
export function ResizeSync() {
  const map = useMap();

  useEffect(() => {
    if (typeof map.getContainer !== 'function') return;
    if (typeof map.invalidateSize !== 'function') return;

    const container = map.getContainer();
    let frame = 0;
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        map.invalidateSize({ animate: false });
      });
    });
    observer.observe(container);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, [map]);

  return null;
}
