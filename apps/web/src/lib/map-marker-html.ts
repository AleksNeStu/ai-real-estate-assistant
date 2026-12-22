import { formatMapPinPrice } from '@/lib/format';

/**
 * The marks every map of the product draws.
 *
 * Three marks, one language, whichever engine is drawing (MapLibre, the
 * Leaflet fallback, the optional Mapbox map):
 *
 *   - the price chip - one listing; the chip says what it costs
 *   - the count disc - several listings in one place: a cluster, a city
 *   - the empty ring - a city of the catalogue that holds nothing yet
 *
 * The look lives in `globals.css` (`.map-chip`, `.map-disc`, `.map-ring`), so
 * hover, focus, the selected state and the theme are one set of rules. This
 * module is plain strings: it imports no map library, so a page that draws
 * MapLibre does not download Leaflet.
 */

/** The box a price chip is centred in: the hit area, and what a fit leaves room for. */
export const CHIP_BOX = { width: 96, height: 28 } as const;

/** Diameters of the count disc, by how many listings it stands for. */
export function discSize(count: number): number {
  if (count >= 50) return 40;
  if (count >= 10) return 34;
  return 28;
}

/** The markup of a price chip. `highlighted` is the selected state. */
export function pricePinHtml(label: string, highlighted = false): string {
  return `<span class="map-chip"${highlighted ? ' data-active="true"' : ''}>${escapeHtml(label)}</span>`;
}

/** The markup of a count disc; a count of zero is the empty ring. */
export function countDiscHtml(count: number, selected = false): string {
  const size = discSize(count);
  const box = `min-width:${size}px;height:${size}px`;
  if (count === 0) return `<span class="map-ring" style="${box}"></span>`;
  return `<span class="map-disc" style="${box}"${selected ? ' data-active="true"' : ''}>${count}</span>`;
}

/**
 * The label of a price chip: the price, in the market's own spelling - the
 * same string the row next to the map prints.
 */
export function pinLabel(price?: number, currency = 'PLN', locale = 'pl-PL'): string {
  return formatMapPinPrice(price, currency, locale);
}

function escapeHtml(value: string): string {
  return value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
