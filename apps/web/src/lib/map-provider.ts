/**
 * Which map library draws the maps.
 *
 * The default is MapLibre GL JS on OpenFreeMap: vector tiles, no key, no
 * request quota, light and dark styles. The previous raster map (Leaflet on
 * the `/api/tiles` proxy) and the optional Mapbox GL map stay reachable
 * through `NEXT_PUBLIC_MAP_PROVIDER`.
 */
export type MapProvider = 'openfreemap' | 'leaflet' | 'mapbox';

/** OpenFreeMap style URLs: a hosted light style and our dark variant. */
export const OPENFREEMAP_STYLE_LIGHT = 'https://tiles.openfreemap.org/styles/positron';
export const OPENFREEMAP_STYLE_DARK = '/map/openfreemap-dark.json';

export const OPENFREEMAP_ATTRIBUTION =
  '<a href="https://openfreemap.org" target="_blank" rel="noreferrer">OpenFreeMap</a> © ' +
  '<a href="https://www.openmaptiles.org/" target="_blank" rel="noreferrer">OpenMapTiles</a> ' +
  'Data <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>';

export function resolveMapProvider(raw: string | undefined = process.env.NEXT_PUBLIC_MAP_PROVIDER): MapProvider {
  const value = (raw ?? '').trim().toLowerCase();
  if (value === 'leaflet' || value === 'mapbox') return value;
  return 'openfreemap';
}
