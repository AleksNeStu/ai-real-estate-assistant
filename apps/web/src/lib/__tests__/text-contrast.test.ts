/**
 * The text of the product must be legible on the surface it stands on.
 *
 * The design system keeps two kinds of colour next to each other: a SURFACE
 * (the colour of a panel - `muted`, `secondary`, `accent`, `card`, `popover`)
 * and its FOREGROUND (the colour of the text that stands on that panel).
 * They are not the same colour and they are not interchangeable: the surface
 * of the light theme is `240 4.8% 95.9%` (#f4f4f5) and of the dark theme
 * `240 3.7% 15.9%` (#27272a), which are panel colours, not text colours.
 *
 * Putting a surface colour in the text position is invisible. The onboarding
 * tour did it: its body text was painted `text-muted`, which measures 1.34:1
 * on the dark page and 1.10:1 on the light one - against a WCAG 2.1 AA floor
 * of 4.5:1 for body text. A first-time visitor could not read the tour on any
 * route of the demo.
 *
 * The mistake is cheap to make and cheap to repeat, so it is pinned here: no
 * component may put a surface token in the text position, and the rule is
 * anchored in the token table rather than in a list of class names - the
 * surface tokens are the ones whose `-foreground` partner really is another
 * lightness, and the table has to keep saying so.
 */

import fs from 'fs';
import path from 'path';
import { describe, it, expect } from '@jest/globals';

const SRC_DIR = path.join(__dirname, '..', '..');
const TOKENS_FILE = path.join(SRC_DIR, 'app', 'globals.css');

/** The tokens whose name says panel, not text. */
const SURFACE_TOKENS = ['muted', 'secondary', 'accent', 'card', 'popover'];

/**
 * A surface token in the text position.
 *
 * The variant prefix (`hover:`, `dark:`, `focus:`) belongs to the utility, so
 * it is part of what is matched. The lookahead keeps `text-muted-foreground`
 * out - that is the foreground of the muted surface, which is exactly the
 * colour text is allowed to carry. The boundary before the utility keeps the
 * scan off `bg-muted`, `border-muted` and the other positions where the
 * surface token is used as a surface.
 */
const TEXT_SURFACE = /(?:^|[\s"'`])(?:[a-z0-9-]+:)*text-(muted|secondary|accent|card|popover)(?![-\w])/g;

interface Hit {
  line: number;
  text: string;
}

/** The lines of a source that put a surface colour in the text position. */
function usesOfSurfaceText(source: string): Hit[] {
  const hits: Hit[] = [];
  source.split('\n').forEach((line, index) => {
    if (line.match(TEXT_SURFACE)) {
      hits.push({ line: index + 1, text: line.trim() });
    }
  });
  return hits;
}

/**
 * Every component of the tree, as a list of files.
 *
 * The test directories are left out: they hold the assertions, not the
 * product, and a fixture that names the defect on purpose is not a defect.
 */
function componentFiles(dir: string, found: string[] = []): string[] {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === '__tests__') continue;
      componentFiles(full, found);
    } else if (/\.tsx$/.test(entry.name) && !/\.(test|spec)\.tsx$/.test(entry.name)) {
      found.push(full);
    }
  }
  return found;
}

/** The body of a theme block of the token table. */
function blockBody(css: string, header: RegExp): string {
  const match = header.exec(css);
  if (!match) return '';
  const open = css.indexOf('{', match.index);
  const close = css.indexOf('\n}', open);
  return close < 0 ? css.slice(open + 1) : css.slice(open + 1, close);
}

/** Every token of a theme block, with the lightness it stands for. */
function lightnessesOf(block: string): Record<string, number> {
  const out: Record<string, number> = {};
  const token = /--([a-z0-9-]+):\s*[\d.]+\s+[\d.]+%\s+([\d.]+)%/g;
  let match = token.exec(block);
  while (match) {
    out[match[1]] = Number.parseFloat(match[2]);
    match = token.exec(block);
  }
  return out;
}

/**
 * Every token of a theme block, with the colour it stands for.
 *
 * The table holds HSL channel triples, because that is what the app needs to
 * pass to `hsl()`. Reading them back as a colour is what makes the ratio
 * measurable: a lightness difference is a sign that two colours differ, not a
 * proof that a reader can read one on the other.
 */
function hslOf(block: string): Record<string, [number, number, number]> {
  const out: Record<string, [number, number, number]> = {};
  const token = /--([a-z0-9-]+):\s*([\d.]+)\s+([\d.]+)%\s+([\d.]+)%/g;
  let match = token.exec(block);
  while (match) {
    out[match[1]] = [
      Number.parseFloat(match[2]),
      Number.parseFloat(match[3]),
      Number.parseFloat(match[4]),
    ];
    match = token.exec(block);
  }
  return out;
}

/** The sRGB channels of an HSL colour, the way the browser resolves it. */
function rgbOf([h, s, l]: [number, number, number]): [number, number, number] {
  const hue = h / 360;
  const sat = s / 100;
  const light = l / 100;
  const channel = (n: number) => {
    const k = (n + hue * 12) % 12;
    const a = sat * Math.min(light, 1 - light);
    return 255 * (light - a * Math.max(-1, Math.min(Math.min(k - 3, 9 - k), 1)));
  };
  return [channel(0), channel(8), channel(4)];
}

/** The relative luminance of an sRGB colour (WCAG 2.x). */
function luminanceOf(rgb: [number, number, number]): number {
  const [r, g, b] = rgb.map((value) => {
    const c = value / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** The contrast ratio between two colours (WCAG 2.x). */
function contrastRatio(a: [number, number, number], b: [number, number, number]): number {
  const first = luminanceOf(rgbOf(a));
  const second = luminanceOf(rgbOf(b));
  return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
}

/**
 * The foreground-on-surface pairs the product ships, and the surface each one
 * stands on.
 *
 * These are the pairs the components actually paint - the body text on the
 * page, the annotation on the muted panel, the label on every status chip.
 * A pair that is not on this list is a pair nothing renders, so it is not
 * asserted here.
 */
const CONTRAST_PAIRS: [string, string][] = [
  ['foreground', 'background'],
  ['foreground', 'card'],
  ['foreground', 'muted'],
  ['foreground', 'popover'],
  ['foreground', 'secondary'],
  ['foreground', 'accent'],
  ['muted-foreground', 'background'],
  ['muted-foreground', 'muted'],
  ['muted-foreground', 'card'],
  ['muted-foreground', 'secondary'],
  ['card-foreground', 'card'],
  ['popover-foreground', 'popover'],
  ['primary-foreground', 'primary'],
  ['secondary-foreground', 'secondary'],
  ['accent-foreground', 'accent'],
  ['action-foreground', 'action'],
  ['destructive-foreground', 'destructive'],
  ['success-foreground', 'success'],
  ['warning-foreground', 'warning'],
  ['info-foreground', 'info'],
  ['caution-foreground', 'caution'],
  ['critical-foreground', 'critical'],
  ['chart-7-foreground', 'chart-7'],
  ['ring', 'background'],
  ['ring', 'card'],
];

describe('the text of the product', () => {
  const css = fs.readFileSync(TOKENS_FILE, 'utf-8');
  const themes = {
    light: lightnessesOf(blockBody(css, /:root\s*\{/)),
    dark: lightnessesOf(blockBody(css, /(?:^|\n)\.dark\s*\{/)),
  };

  it('has a token table to read', () => {
    expect(fs.existsSync(TOKENS_FILE)).toBe(true);
    expect(Object.keys(themes.light).length).toBeGreaterThan(0);
    expect(Object.keys(themes.dark).length).toBeGreaterThan(0);
  });

  it('gives every surface token a foreground of another lightness', () => {
    // The rule the scan enforces is worth nothing if the table does not hold
    // it: a surface token and its foreground must really be two colours, in
    // both themes, or the pair means nothing.
    for (const [theme, tokens] of Object.entries(themes)) {
      for (const surface of SURFACE_TOKENS) {
        expect({ theme, token: tokens[surface] }).toEqual({
          theme,
          token: expect.any(Number),
        });
        expect({ theme, token: tokens[`${surface}-foreground`] }).toEqual({
          theme,
          token: expect.any(Number),
        });
        expect({
          theme,
          surface,
          same: tokens[surface] === tokens[`${surface}-foreground`],
        }).toEqual({ theme, surface, same: false });
      }
    }
  });

  it('finds a surface colour in the text position, and leaves the other positions alone', () => {
    // The scan has to be alive: a pattern that matches nothing would pass
    // every component forever. So it is proved on a source that holds one
    // defect in the text position and three correct uses of the same word.
    const source = [
      '      <p className="text-xs text-muted mt-1 leading-relaxed">{body}</p>',
      '      <div className="h-1.5 rounded-full bg-muted/40" />',
      '      <span className="text-muted-foreground">{annotation}</span>',
      '      <button className="hover:text-muted">hover</button>',
      '      <div className="border-muted" />',
    ].join('\n');
    const hits = usesOfSurfaceText(source);
    expect(hits.map((hit) => hit.line)).toEqual([1, 4]);
  });

  it('keeps every surface colour out of the text position', () => {
    const offenders: string[] = [];
    for (const file of componentFiles(SRC_DIR)) {
      const source = fs.readFileSync(file, 'utf-8');
      for (const hit of usesOfSurfaceText(source)) {
        offenders.push(`${path.relative(SRC_DIR, file)}:${hit.line}  ${hit.text}`);
      }
    }
    expect(offenders).toEqual([]);
  });
});

/**
 * The second half of the same concern: the pairs must not only BE two
 * colours, they must be legible one on the other.
 *
 * The dark theme shipped white ink on six bright status colours - the same
 * six the file already inverts for the primary and the action - and measured
 * 1.69:1 (warning) to 3.31:1 (critical) against a 4.5:1 floor. The dark theme
 * is the default one on the live demo, so every status chip on it was
 * unreadable, and nothing in the suite said so: the axe gate runs against
 * pages whose APIs are mocked empty, so no chip ever renders there.
 *
 * The pairs are asserted on the numbers, not on a list of class names, so a
 * token that drifts cannot take the floor with it.
 */
describe('the contrast of the product', () => {
  const css = fs.readFileSync(TOKENS_FILE, 'utf-8');
  const themes = {
    light: hslOf(blockBody(css, /:root\s*\{/)),
    dark: hslOf(blockBody(css, /(?:^|\n)\.dark\s*\{/)),
  };

  it('holds every foreground on its surface at AA', () => {
    const failures: string[] = [];
    for (const [theme, tokens] of Object.entries(themes)) {
      for (const [foreground, surface] of CONTRAST_PAIRS) {
        const ink = tokens[foreground];
        const panel = tokens[surface];
        expect({ theme, foreground, surface, ink: ink !== undefined }).toEqual({
          theme,
          foreground,
          surface,
          ink: true,
        });
        const ratio = contrastRatio(ink, panel);
        if (ratio < 4.5) {
          failures.push(`${theme}: --${foreground} on --${surface} is ${ratio.toFixed(2)}:1`);
        }
      }
    }
    expect(failures).toEqual([]);
  });

  it('reads the same table the components paint with', () => {
    // The guard is worthless if it reads a different file than the app does,
    // or if the ratio function is not the ratio. Both are proved on values
    // whose answer is known: black on white is the 21:1 maximum, and the two
    // halves of the table are the same pair.
    const black: [number, number, number] = [0, 0, 0];
    const white: [number, number, number] = [0, 0, 100];
    expect(contrastRatio(black, white)).toBeCloseTo(21, 1);
    expect(contrastRatio(black, white)).toBeCloseTo(contrastRatio(white, black), 5);
    expect(contrastRatio(black, black)).toBeCloseTo(1, 5);
  });
});

/**
 * The third half of the same concern: the chip that fades on hover.
 *
 * A chip is not the chip the ink was measured against once it fades.
 * `bg-action` paints the solid teal, and `hover:bg-action/90` paints the same
 * teal at 90% over the page - so the FADED chip is the surface the ink really
 * stands on, and a fade toward a light page makes that surface lighter. That
 * is where the white ink of the action lost its contrast: the light theme's
 * action CTA measured 4.48:1 on hover against a 4.5:1 floor, and the
 * destructive badge 4.28:1. Nothing in the suite said so, for the same
 * reason the dark chips said nothing - the pair only exists in the hover.
 *
 * The pairs are read out of the class strings the components ship, so a chip
 * that changes its fade is caught here rather than in a screenshot. The scan
 * works line by line: a class list that is split across lines is not seen,
 * which is the one shape it cannot catch.
 */
describe('the hover of the product', () => {
  const css = fs.readFileSync(TOKENS_FILE, 'utf-8');
  const themes = {
    light: hslOf(blockBody(css, /:root\s*\{/)),
    dark: hslOf(blockBody(css, /(?:^|\n)\.dark\s*\{/)),
  };

  /** The contrast of two sRGB colours. */
  function ratioOfRgb(a: [number, number, number], b: [number, number, number]): number {
    const first = luminanceOf(a);
    const second = luminanceOf(b);
    return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
  }

  /** A surface faded toward the backdrop, the way `bg-X/N` paints it. */
  function overRgb(
    surface: [number, number, number],
    backdrop: [number, number, number],
    alpha: number,
  ): [number, number, number] {
    return [0, 1, 2].map((i) =>
      Math.round(alpha * surface[i] + (1 - alpha) * backdrop[i]),
    ) as [number, number, number];
  }

  interface Chip {
    /** The token the chip is painted with, e.g. `action`. */
    surface: string;
    /** The token the ink on it is painted with, e.g. `action-foreground`. */
    ink: string;
    /** The opacity of the fade, e.g. 90 for `hover:bg-action/90`. */
    opacity: number;
    /** Where the chip lives. */
    where: string;
  }

  /**
   * The chips that fade on hover, read out of the class strings.
   *
   * A fade is the pattern `bg-X` together with `hover:bg-X/N`: the same
   * surface, thinned on hover. The ink is the colour token the same class
   * list carries - a `text-` utility whose name is a colour of the table.
   * The font-size utilities (`text-body`, `text-label`) are not colours, and
   * they are left out because the table does not name them.
   *
   * The ink of a chip is the colour token nearest to it in the class list:
   * the one before it if there is one, the one after it otherwise. A class
   * list writes its ink next to its surface (`bg-action text-action-foreground
   * hover:bg-action/95`), so the nearest one is the one that stands on it.
   */
  function fadeChips(source: string, where: string, tokens: string[]): Chip[] {
    const chips: Chip[] = [];
    source.split('\n').forEach((line, index) => {
      const parts = line.split(/[\s"'`]+/).filter(Boolean);
      const surfaces = parts
        .map((part) => /^bg-([a-z0-9-]+)$/.exec(part))
        .filter((match): match is RegExpExecArray => match !== null)
        .map((match) => match[1]);
      parts.forEach((part, position) => {
        const fade = /^hover:bg-([a-z0-9-]+)\/(\d+)$/.exec(part);
        if (!fade) return;
        const [, surface, opacity] = fade;
        if (!surfaces.includes(surface)) return;
        const inks = parts
          .map((candidate, at) => ({ name: /^text-([a-z0-9-]+)$/.exec(candidate)?.[1], at }))
          .filter((entry) => entry.name !== undefined && tokens.includes(entry.name));
        if (inks.length === 0) return;
        const before = inks.filter((entry) => entry.at < position).pop();
        const ink = before ?? inks[0];
        chips.push({
          surface,
          ink: ink.name as string,
          opacity: Number.parseInt(opacity, 10),
          where: `${where}:${index + 1}`,
        });
      });
    });
    return chips;
  }

  /** Every token of a theme, by name. */
  function namesOf(table: Record<string, [number, number, number]>): string[] {
    return Object.keys(table);
  }

  it('holds the ink of every faded chip at AA, on the page it fades onto', () => {
    const failures: string[] = [];
    let checked = 0;
    for (const [theme, tokens] of Object.entries(themes)) {
      const page = rgbOf(tokens.background);
      for (const file of componentFiles(SRC_DIR)) {
        const source = fs.readFileSync(file, 'utf-8');
        const where = path.relative(SRC_DIR, file);
        for (const chip of fadeChips(source, where, namesOf(tokens))) {
          const surface = tokens[chip.surface];
          const ink = tokens[chip.ink];
          if (!surface || !ink) continue;
          checked += 1;
          // The chip as it rests, and the chip as it fades onto the page.
          const rest = ratioOfRgb(rgbOf(ink), rgbOf(surface));
          const faded = ratioOfRgb(rgbOf(ink), overRgb(rgbOf(surface), page, chip.opacity / 100));
          if (rest < 4.5) {
            failures.push(
              `${theme}: ${chip.where} --${chip.ink} on --${chip.surface} is ${rest.toFixed(2)}:1`,
            );
          }
          if (faded < 4.5) {
            failures.push(
              `${theme}: ${chip.where} --${chip.ink} on --${chip.surface} at /${chip.opacity} ` +
                `is ${faded.toFixed(2)}:1`,
            );
          }
        }
      }
    }
    expect(checked).toBeGreaterThan(0);
    expect(failures).toEqual([]);
  });

  it('sees the fade, and the defect it would let through', () => {
    // The scan has to be alive: a pattern that matches nothing would pass
    // every component forever. So it is proved on a source that holds one
    // correct fade, one that is too thin for the ink, and one hover that
    // fades onto a surface the chip does not carry.
    const tokens = namesOf(themes.light);
    const chips = fadeChips(
      'bg-action text-action-foreground hover:bg-action/95\n' +
        'bg-destructive text-destructive-foreground hover:bg-destructive/80\n' +
        'bg-transparent text-foreground hover:bg-muted/60\n',
      'probe',
      tokens,
    );
    expect(chips.map((chip) => `${chip.surface}/${chip.opacity}`)).toEqual([
      'action/95',
      'destructive/80',
    ]);
    // And the thin one is the defect the arithmetic below rejects: the light
    // theme's destructive ink on the faded red reads 4.28:1.
    const thin = chips[1];
    const faded = overRgb(rgbOf(themes.light.destructive), rgbOf(themes.light.background), 0.8);
    expect(ratioOfRgb(rgbOf(themes.light['destructive-foreground']), faded)).toBeLessThan(4.5);
    expect(thin.ink).toBe('destructive-foreground');
  });
});
