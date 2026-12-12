'use strict';

/**
 * The colour helpers of the build.
 *
 * The token file carries colours as HSL triples; the artifact shows them as
 * hex swatches and measures their contrast, so both conversions live here.
 */

/** An HSL triple as the token file writes it -> {h, s, l}. */
function parseHsl(value) {
  const parts = String(value).split(/\s+/);
  if (parts.length !== 3) return null;
  const h = Number.parseFloat(parts[0]);
  const s = Number.parseFloat(parts[1]);
  const l = Number.parseFloat(parts[2]);
  if ([h, s, l].some((n) => Number.isNaN(n))) return null;
  return { h, s: s / 100, l: l / 100 };
}

/** An HSL triple -> `#rrggbb`, the way a browser renders it. */
function hslToHex(value) {
  const hsl = parseHsl(value);
  if (!hsl) return null;
  const { h, s, l } = hsl;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const hp = (((h % 360) + 360) % 360) / 60;
  const x = c * (1 - Math.abs((hp % 2) - 1));
  let rgb;
  if (hp < 1) rgb = [c, x, 0];
  else if (hp < 2) rgb = [x, c, 0];
  else if (hp < 3) rgb = [0, c, x];
  else if (hp < 4) rgb = [0, x, c];
  else if (hp < 5) rgb = [x, 0, c];
  else rgb = [c, 0, x];
  const m = l - c / 2;
  const to = (n) =>
    Math.round((n + m) * 255)
      .toString(16)
      .padStart(2, '0');
  return `#${to(rgb[0])}${to(rgb[1])}${to(rgb[2])}`;
}

/** The relative luminance of a colour, per WCAG 2.x. */
function luminance(value) {
  const hsl = parseHsl(value);
  if (!hsl) return null;
  const { h, s, l } = hsl;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const hp = (((h % 360) + 360) % 360) / 60;
  const x = c * (1 - Math.abs((hp % 2) - 1));
  let rgb;
  if (hp < 1) rgb = [c, x, 0];
  else if (hp < 2) rgb = [x, c, 0];
  else if (hp < 3) rgb = [0, c, x];
  else if (hp < 4) rgb = [0, x, c];
  else if (hp < 5) rgb = [x, 0, c];
  else rgb = [c, 0, x];
  const m = l - c / 2;
  return rgb
    .map((n) => n + m)
    .map((n) => (n <= 0.03928 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4))
    .reduce((acc, n, i) => acc + n * [0.2126, 0.7152, 0.0722][i], 0);
}

/** The contrast ratio between two colours, per WCAG 2.x. */
function contrast(a, b) {
  const la = luminance(a);
  const lb = luminance(b);
  if (la === null || lb === null) return null;
  const [hi, lo] = la > lb ? [la, lb] : [lb, la];
  return (hi + 0.05) / (lo + 0.05);
}

module.exports = { parseHsl, hslToHex, luminance, contrast };
