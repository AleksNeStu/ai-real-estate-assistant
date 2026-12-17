import {
  OPENFREEMAP_ATTRIBUTION,
  OPENFREEMAP_STYLE_DARK,
  OPENFREEMAP_STYLE_LIGHT,
  resolveMapProvider,
} from '../map-provider';

describe('resolveMapProvider', () => {
  it('defaults to the keyless MapLibre + OpenFreeMap map', () => {
    expect(resolveMapProvider(undefined)).toBe('openfreemap');
    expect(resolveMapProvider('')).toBe('openfreemap');
    expect(resolveMapProvider('something-else')).toBe('openfreemap');
  });

  it('keeps the Leaflet raster map and Mapbox reachable by name', () => {
    expect(resolveMapProvider('leaflet')).toBe('leaflet');
    expect(resolveMapProvider('  LEAFLET ')).toBe('leaflet');
    expect(resolveMapProvider('mapbox')).toBe('mapbox');
  });

  it('points the light style at OpenFreeMap and the dark style at the local file', () => {
    expect(OPENFREEMAP_STYLE_LIGHT).toBe('https://tiles.openfreemap.org/styles/positron');
    expect(OPENFREEMAP_STYLE_DARK).toBe('/map/openfreemap-dark.json');
    expect(OPENFREEMAP_ATTRIBUTION).toContain('OpenFreeMap');
    expect(OPENFREEMAP_ATTRIBUTION).toContain('OpenStreetMap');
  });
});
