import maplibregl, { type Map as MaplibreMap, type Marker } from 'maplibre-gl';

import { CHIP_BOX } from '@/lib/map-marker-html';

/**
 * One marker of a MapLibre map: a real button that holds one of the shared
 * marks (`lib/map-marker-html`).
 *
 * A button is focusable, answers Enter and Space and is announced with its
 * label, so the listings on the map can be reached without a pointer. The
 * marks are DOM nodes and not a map layer: they carry the design tokens and
 * follow the theme without a rebuild.
 */
export interface MapMarkerOptions {
  html: string;
  lngLat: [number, number];
  /** What the marker says to a screen reader. */
  label: string;
  testId: string;
  data?: Record<string, string>;
  onActivate: () => void;
  /** Pointer or focus on the marker: `true` in, `false` out. */
  onHighlight?: (on: boolean) => void;
}

export function addMapMarker(map: MaplibreMap, options: MapMarkerOptions): Marker {
  const element = document.createElement('button');
  element.type = 'button';
  element.className = 'map-marker';
  element.style.minWidth = `${CHIP_BOX.height}px`;
  element.style.height = `${CHIP_BOX.height}px`;
  element.innerHTML = options.html;
  element.setAttribute('aria-label', options.label);
  element.setAttribute('data-testid', options.testId);
  for (const [key, value] of Object.entries(options.data ?? {})) {
    element.setAttribute(`data-${key}`, value);
  }
  element.addEventListener('click', (event) => {
    // The map under the marker must not read the click as its own.
    event.stopPropagation();
    options.onActivate();
  });
  if (options.onHighlight) {
    const { onHighlight } = options;
    element.addEventListener('mouseenter', () => onHighlight(true));
    element.addEventListener('mouseleave', () => onHighlight(false));
    element.addEventListener('focus', () => onHighlight(true));
    element.addEventListener('blur', () => onHighlight(false));
  }
  return new maplibregl.Marker({ element, anchor: 'center' }).setLngLat(options.lngLat).addTo(map);
}

/** Marks the marker of one listing as the active one, and only that one. */
export function highlightMarker(container: HTMLElement | null, id: string | null): void {
  if (!container) return;
  for (const marker of container.querySelectorAll<HTMLElement>('.map-marker[data-id]')) {
    const active = id !== null && marker.getAttribute('data-id') === id;
    marker.toggleAttribute('data-active', active);
  }
}
