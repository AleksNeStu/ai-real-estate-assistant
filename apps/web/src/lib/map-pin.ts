import { divIcon } from 'leaflet';

import { CHIP_BOX, countDiscHtml, discSize, pricePinHtml } from '@/lib/map-marker-html';

export { pinLabel, pricePinHtml } from '@/lib/map-marker-html';

/**
 * The shared marks as Leaflet icons (the raster fallback).
 *
 * The pin is the price: a dot tells the visitor where a listing is, the price
 * tells them whether it is worth the click. The chip is centred in a box that
 * Leaflet can measure, and the box is what the visitor clicks - a zero-sized
 * marker has no hit area, and an assistive technology sees an element with no
 * size at all.
 */
export function pricePin(label: string, highlighted = false): ReturnType<typeof divIcon> {
  return divIcon({
    className: '',
    html: `<span class="map-marker">${pricePinHtml(label, highlighted)}</span>`,
    iconSize: [CHIP_BOX.width, CHIP_BOX.height],
    iconAnchor: [CHIP_BOX.width / 2, CHIP_BOX.height / 2],
  });
}

/** A cluster or a city as a Leaflet icon. */
export function countPin(count: number, selected = false): ReturnType<typeof divIcon> {
  const size = discSize(count);
  return divIcon({
    className: '',
    html: `<span class="map-marker">${countDiscHtml(count, selected)}</span>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}
