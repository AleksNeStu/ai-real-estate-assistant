import fs from 'node:fs';
import path from 'node:path';

import {
  OPENFREEMAP_ATTRIBUTION,
  OPENFREEMAP_STYLE_DARK,
  OPENFREEMAP_STYLE_LIGHT,
  resolveMapProvider,
} from '../map-provider';

type StyleLayer = {
  id: string;
  paint?: Record<string, unknown>;
};

/** Relative luminance of an `rgb()`/`rgba()`/`#hex` colour, 0..1. */
function luminance(value: unknown): number {
  const color = Array.isArray(value) ? value[value.length - 1] : value;
  if (typeof color !== 'string') throw new Error(`unsupported colour ${String(color)}`);
  const rgb = color.startsWith('#')
    ? [1, 3, 5].map((i) => Number.parseInt(color.slice(i, i + 2), 16))
    : (color.match(/[\d.]+/g) ?? []).slice(0, 3).map(Number);
  const [r, g, b] = rgb.map((channel) => {
    const c = channel / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: number, b: number): number {
  const [hi, lo] = a > b ? [a, b] : [b, a];
  return (hi + 0.05) / (lo + 0.05);
}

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

  it('points both themes at the style files this repository ships', () => {
    expect(OPENFREEMAP_STYLE_LIGHT).toBe('/map/openfreemap-light.json');
    expect(OPENFREEMAP_STYLE_DARK).toBe('/map/openfreemap-dark.json');
    expect(OPENFREEMAP_ATTRIBUTION).toContain('OpenFreeMap');
    expect(OPENFREEMAP_ATTRIBUTION).toContain('OpenStreetMap');
  });
});

describe('the local dark map style', () => {
  const stylePath = path.join(process.cwd(), 'public', 'map', 'openfreemap-dark.json');
  const style = JSON.parse(fs.readFileSync(stylePath, 'utf8')) as { layers: StyleLayer[] };
  const paintOf = (id: string) => {
    const layer = style.layers.find((candidate) => candidate.id === id);
    if (!layer?.paint) throw new Error(`missing layer ${id}`);
    return layer.paint;
  };

  it('keeps the ground and buildings dark but off pure black', () => {
    const ground = luminance(paintOf('background')['background-color']);
    expect(ground).toBeGreaterThan(0.01);
    expect(ground).toBeLessThan(0.06);
    expect(luminance(paintOf('building')['fill-color'])).toBeGreaterThan(ground);
    expect(luminance(paintOf('building')['fill-outline-color'])).toBeGreaterThan(
      luminance(paintOf('building')['fill-color'])
    );
  });

  it('draws roads as readable slate lines, never pure white', () => {
    const ground = luminance(paintOf('background')['background-color']);
    const minor = luminance(paintOf('highway_minor')['line-color']);
    const major = luminance(paintOf('highway_major_inner')['line-color']);
    const motorway = luminance(paintOf('highway_motorway_inner')['line-color']);
    expect(contrast(minor, ground)).toBeGreaterThan(1.8);
    expect(contrast(major, minor)).toBeGreaterThan(1.8);
    expect(motorway).toBeGreaterThan(major);
    expect(contrast(motorway, ground)).toBeLessThan(10);
  });

  it('sets light label ink with a dark halo so names stay legible', () => {
    const ground = luminance(paintOf('background')['background-color']);
    for (const id of [
      'highway-name-minor',
      'highway-name-major',
      'label_other',
      'label_city',
    ]) {
      const paint = paintOf(id);
      const ink = luminance(paint['text-color']);
      const halo = luminance(paint['text-halo-color']);
      expect(contrast(ink, ground)).toBeGreaterThan(4.5);
      expect(ink).toBeGreaterThan(halo);
      expect(halo).toBeLessThan(0.06);
    }
  });
});

describe('the local light map style', () => {
  const read = (name: string) =>
    JSON.parse(
      fs.readFileSync(path.join(process.cwd(), 'public', 'map', name), 'utf8')
    ) as { layers: StyleLayer[] };
  const light = read('openfreemap-light.json');
  const dark = read('openfreemap-dark.json');
  const paintOf = (id: string) => light.layers.find((layer) => layer.id === id)?.paint ?? {};

  it('draws the same layers as the dark style, so a theme switch changes the ink and nothing else', () => {
    expect(light.layers.map((layer) => layer.id)).toEqual(dark.layers.map((layer) => layer.id));
  });

  it('keeps its labels legible on the ground', () => {
    const ground = luminance(paintOf('background')['background-color']);
    expect(ground).toBeGreaterThan(0.8);
    for (const id of ['highway-name-minor', 'highway-name-major', 'label_other', 'label_city']) {
      expect(contrast(luminance(paintOf(id)['text-color']), ground)).toBeGreaterThan(4.5);
    }
  });
});
