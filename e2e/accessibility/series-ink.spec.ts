/**
 * The series and its ink, measured in the browser.
 *
 * The unit suite (`apps/web/src/lib/__tests__/text-contrast.test.ts`) proves the
 * arithmetic: it reads the token table and computes the ratios. This proves the
 * RENDER - that the compiled stylesheet really paints those colours, in both
 * themes, on the three surfaces a piece of series text stands on: the page,
 * the muted panel and the chart's own /10 tint (the chip a number in a factor
 * card is painted on).
 *
 * The surface it measures is the design-system artifact, because that page
 * carries the real token blocks and the real compiled Tailwind CSS, and it
 * renders every series ink on every one of those three surfaces. The artifact
 * is a committed file, so this runs the same in CI and on a workstation.
 *
 * The first check is the freshness of the artifact: it carries the token
 * values it was built from, and they have to be the values the source says
 * today. A stale artifact would measure a palette that no longer exists, and
 * would pass while proving nothing.
 */

import { execFileSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import { test, expect, type Page } from '@playwright/test';

/** The eight series slots, in the order the charts use them. */
const SERIES = [1, 2, 3, 4, 5, 6, 7, 8];

/** The AA floor for text. */
const TEXT_FLOOR = 4.5;

/** The floor for a graphic that carries meaning (WCAG 1.4.11). */
const MARK_FLOOR = 3;

interface Sample {
  series: string;
  surface: string;
  color: string;
  background: string;
  ratio: number;
  /** The text colour the page really painted, as RGB. */
  ink: [number, number, number];
}

/**
 * The root of the repository.
 *
 * Playwright's `config.rootDir` is the directory the specs live in, so the
 * root is found by walking up to the one that holds the artifact's builder.
 */
function repoRoot(rootDir: string): string {
  let dir = rootDir;
  for (let depth = 0; depth < 5; depth += 1) {
    if (fs.existsSync(path.join(dir, 'scripts', 'design', 'build_design_system.js'))) return dir;
    const parent = path.dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  return path.resolve(rootDir, '..');
}

/** The file URL of the artifact, in the form a browser accepts. */
function artifactUrl(rootDir: string): string {
  const root = repoRoot(rootDir);
  const file = path.join(root, 'docs', 'design-system', 'index.html');
  // The artifact is gitignored, so a clean checkout (CI) has none: it is
  // built from the checkout's own stylesheet - the file is ignored by git.
  if (!fs.existsSync(file)) {
    execFileSync(process.execPath, [path.join(root, 'scripts', 'design', 'build_design_system.js')], {
      cwd: root,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
  }
  return `file://${file.replace(/\\/g, '/')}`;
}

/**
 * The colours the page really paints.
 *
 * Every number below is read out of the rendered page: the text colour is the
 * computed `color`, the background is the computed `background-color` of the
 * sample, and a background that carries alpha (the /10 tint) is composited
 * over the page behind it - the way the browser paints it.
 */
async function readSamples(page: Page): Promise<Sample[]> {
  return page.evaluate(() => {
    interface Painted {
      rgb: [number, number, number];
      alpha: number;
    }

    const parse = (value: string): Painted => {
      const match = value.match(/rgba?\(([^)]+)\)/);
      if (!match) return { rgb: [0, 0, 0], alpha: 0 };
      const parts = match[1].split(/[,/]/).map((part) => Number.parseFloat(part.trim()));
      return {
        rgb: [parts[0], parts[1], parts[2]],
        alpha: parts.length > 3 ? parts[3] : 1,
      };
    };
    const over = (foreground: Painted, backdrop: [number, number, number]): [number, number, number] =>
      [
        foreground.rgb[0] * foreground.alpha + backdrop[0] * (1 - foreground.alpha),
        foreground.rgb[1] * foreground.alpha + backdrop[1] * (1 - foreground.alpha),
        foreground.rgb[2] * foreground.alpha + backdrop[2] * (1 - foreground.alpha),
      ];
    const luminance = (rgb: [number, number, number]): number => {
      const channel = (value: number) => {
        const c = value / 255;
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
      };
      return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2]);
    };
    const ratio = (a: [number, number, number], b: [number, number, number]): number => {
      const first = luminance(a);
      const second = luminance(b);
      return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
    };

    const pageBackground = parse(getComputedStyle(document.body).backgroundColor).rgb;

    const samples: {
      series: string;
      surface: string;
      color: string;
      background: string;
      ratio: number;
      ink: [number, number, number];
    }[] = [];

    document.querySelectorAll<HTMLElement>('[data-series]').forEach((block) => {
      const series = block.getAttribute('data-series') ?? '';
      block.querySelectorAll<HTMLElement>('.ds-ink').forEach((sample) => {
        const style = getComputedStyle(sample);
        const own = parse(style.backgroundColor);
        const painted = own.alpha >= 1 ? own.rgb : over(own, pageBackground);
        const text = parse(style.color).rgb;
        samples.push({
          series,
          surface: sample.getAttribute('data-surface') ?? '',
          color: style.color,
          background: `rgb(${painted.map((c) => Math.round(c)).join(', ')})`,
          ratio: ratio(text, painted),
          ink: text.map((c) => Math.round(c)) as [number, number, number],
        });
      });
    });

    return samples;
  });
}

/**
 * The series colours the page paints as graphics.
 *
 * The palette table carries the ramp twice: the light cell is pinned to the
 * light tokens, the dark cell follows the theme of the page. Both are marks -
 * a legend swatch, a badge fill, a chart stroke - and WCAG 1.4.11 asks 3:1
 * of them.
 */
async function readMarks(page: Page): Promise<{ series: string; ratio: number }[]> {
  return page.evaluate(() => {
    const parse = (value: string): [number, number, number] => {
      const match = value.match(/rgba?\(([^)]+)\)/);
      if (!match) return [0, 0, 0];
      const parts = match[1].split(/[,/]/).map((part) => Number.parseFloat(part.trim()));
      return [parts[0], parts[1], parts[2]];
    };
    const luminance = (rgb: [number, number, number]): number => {
      const channel = (value: number) => {
        const c = value / 255;
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
      };
      return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2]);
    };
    const ratio = (a: [number, number, number], b: [number, number, number]): number => {
      const first = luminance(a);
      const second = luminance(b);
      return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
    };

    const pageBackground = parse(getComputedStyle(document.body).backgroundColor);
    const marks: { series: string; ratio: number }[] = [];

    document.querySelectorAll<HTMLElement>('.ds-swatch').forEach((swatch) => {
      const title = swatch.getAttribute('title') ?? '';
      const series = title.match(/^bg-(chart-\d)$/)?.[1];
      if (!series) return;
      marks.push({
        series,
        ratio: ratio(parse(getComputedStyle(swatch).backgroundColor), pageBackground),
      });
    });

    return marks;
  });
}

/**
 * The RGB a token's HSL channels paint to.
 *
 * The browser rounds the channels it renders, so the comparison carries a
 * tolerance of two levels a channel - far below anything a hue shift could
 * hide.
 */
function hslToRgb(value: string): [number, number, number] {
  const parts = value.trim().split(/[\s/]+/).map((part) => Number.parseFloat(part));
  const [h, s, l] = parts;
  const sat = s / 100;
  const light = l / 100;
  const k = (n: number) => (n + h / 30) % 12;
  const a = sat * Math.min(light, 1 - light);
  const channel = (n: number) => {
    const value = light - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)));
    return Math.round(value * 255);
  };
  return [channel(0), channel(8), channel(4)];
}

/** The sRGB channels of a `rgb()` string, as the browser paints it. */
function parseRgb(value: string): [number, number, number] {
  const match = value.match(/rgba?\(([^)]+)\)/);
  if (!match) return [0, 0, 0];
  const parts = match[1].split(/[,/]/).map((part) => Number.parseFloat(part.trim()));
  return [parts[0], parts[1], parts[2]];
}

/** The token table of the source, the way the artifact's snapshot carries it. */
function sourceTokens(rootDir: string): Record<string, Record<string, string>> {
  const css = fs.readFileSync(
    path.join(repoRoot(rootDir), 'apps', 'web', 'src', 'app', 'globals.css'),
    'utf-8',
  );
  const blockOf = (header: RegExp): string => {
    const match = header.exec(css);
    if (!match) return '';
    const open = css.indexOf('{', match.index);
    const close = css.indexOf('\n}', open);
    return close < 0 ? css.slice(open + 1) : css.slice(open + 1, close);
  };
  const tokensOf = (block: string): Record<string, string> => {
    // The same shape the builder reads: every declaration of the block, with
    // its value as the file writes it.
    const out: Record<string, string> = {};
    const token = /--([a-z0-9-]+):\s*([^;]+);/g;
    let match = token.exec(block);
    while (match) {
      out[match[1]] = match[2].trim().replace(/\s+/g, ' ');
      match = token.exec(block);
    }
    return out;
  };
  return {
    light: tokensOf(blockOf(/:root\s*\{/)),
    dark: tokensOf(blockOf(/(?:^|\n)\.dark\s*\{/)),
  };
}

test.describe('the series and its ink', () => {
  test('the artifact is the palette of today', async ({ page }, testInfo) => {
    // The artifact is one page at one width - the three viewport profiles of
    // the suite would measure the same thing three times.
    test.skip(testInfo.project.name !== 'desktop-chromium', 'one viewport is enough');

    await page.goto(artifactUrl(testInfo.config.rootDir));
    const snapshot = await page.evaluate(() => {
      const element = document.getElementById('design-system-tokens');
      return element ? JSON.parse(element.textContent ?? '{}') : {};
    });
    const source = sourceTokens(testInfo.config.rootDir);
    expect(snapshot.light).toEqual(source.light);
    expect(snapshot.dark).toEqual(source.dark);
  });

  test('every ink reads at AA on every surface it stands on, in both themes', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'one viewport is enough');

    await page.goto(artifactUrl(testInfo.config.rootDir));

    const snapshot = (await page.evaluate(() => {
      const element = document.getElementById('design-system-tokens');
      return element ? JSON.parse(element.textContent ?? '{}') : {};
    })) as { light?: Record<string, string>; dark?: Record<string, string> };

    const failures: string[] = [];
    for (const theme of ['light', 'dark'] as const) {
      if (theme === 'dark') {
        await page.click('#ds-theme');
      }
      const samples = await readSamples(page);
      expect(samples.length).toBe(SERIES.length * 3);
      for (const sample of samples) {
        if (sample.ratio < TEXT_FLOOR) {
          failures.push(
            `${theme}: ${sample.series} ink on the ${sample.surface} is ` +
              `${sample.ratio.toFixed(2)}:1 (${sample.color} on ${sample.background})`,
          );
        }
        // The ink must be the ink and not an inherited colour: a utility
        // class that does not exist paints the parent's foreground, and the
        // foreground reads at AA everywhere - the ratio alone cannot tell
        // the two apart.
        const declared = snapshot[theme]?.[`${sample.series}-ink`];
        if (!declared) {
          failures.push(`${theme}: ${sample.series} has no ink token`);
          continue;
        }
        const expected = hslToRgb(declared);
        const drift = expected.map((channel, index) => Math.abs(channel - sample.ink[index]));
        if (Math.max(...drift) > 2) {
          failures.push(
            `${theme}: ${sample.series} ink paints rgb(${sample.ink.join(', ')}), ` +
              `but the token declares rgb(${expected.join(', ')})`,
          );
        }
      }
    }
    expect(failures).toEqual([]);
  });

  test('every series reads at the mark floor, in both themes', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'one viewport is enough');

    await page.goto(artifactUrl(testInfo.config.rootDir));

    const failures: string[] = [];
    for (const theme of ['light', 'dark'] as const) {
      if (theme === 'dark') {
        await page.click('#ds-theme');
      }
      const marks = await readMarks(page);
      expect(marks.length).toBeGreaterThan(0);
      for (const mark of marks) {
        if (mark.ratio < MARK_FLOOR) {
          failures.push(`${theme}: ${mark.series} as a mark is ${mark.ratio.toFixed(2)}:1`);
        }
      }
    }
    expect(failures).toEqual([]);
  });
});

/**
 * The map popup, measured in the browser.
 *
 * Both map libraries bring their own surface - Mapbox a white content box
 * with a white tip, Leaflet a white wrapper with a white tip - and the app
 * paints its own tokens inside them: the muted note of the location and the
 * specs, the price in the ink of the first series. On the library's white
 * the dark theme's ink measured 2.57:1.
 *
 * The unit suite proves the arithmetic on the tokens. This proves the
 * CASCADE - that the app's rule wins over the vendor's in the browser, and
 * that it does so in the worst order there is: the vendor stylesheet is
 * loaded AFTER the app's, which is what happens in the application itself,
 * where `mapbox-gl.css` is imported by the component and can arrive after
 * `globals.css`.
 */
test.describe('the map popup', () => {
  /** The vendor stylesheet of a map library, read out of the tree. */
  function vendorCss(rootDir: string, library: 'mapbox-gl' | 'leaflet'): string {
    const file = path.join(
      repoRoot(rootDir),
      'apps',
      'web',
      'node_modules',
      library,
      'dist',
      library === 'mapbox-gl' ? 'mapbox-gl.css' : 'leaflet.css',
    );
    return fs.readFileSync(file, 'utf-8');
  }

  /**
   * The popup, as the library builds it.
   *
   * The markup is the library's own shape - the container with the anchor
   * class, the tip, the content box and the close button - and the content
   * is the markup `generatePopupHTML` writes
   * (`apps/web/src/components/search/property-map-popup.tsx`).
   */
  async function openPopup(page: Page, library: 'mapbox' | 'leaflet'): Promise<void> {
    await page.evaluate((which) => {
      const id = `ds-popup-harness-${which}`;
      document.getElementById(id)?.remove();
      const harness = document.createElement('div');
      harness.id = id;
      harness.style.cssText = 'position:fixed;left:0;top:0;width:420px;height:260px;pointer-events:none;';
      if (which === 'mapbox') {
        harness.innerHTML = `
          <div class="mapboxgl-popup mapboxgl-popup-anchor-bottom" style="position:absolute;left:20px;top:20px;">
            <div class="mapboxgl-popup-tip"></div>
            <div class="mapboxgl-popup-content">
              <div style="min-width:180px;max-width:240px;font-family:inherit;">
                <div style="padding:8px;">
                  <div style="font-weight:600;font-size:14px;margin-bottom:4px;">Zürich, Enge</div>
                  <div style="font-size:12px;color:hsl(var(--muted-foreground));margin-bottom:4px;">Zürich, Switzerland</div>
                  <div style="font-size:18px;font-weight:700;color:hsl(var(--chart-1-ink));margin-bottom:4px;">CHF 1,200,000</div>
                  <div style="font-size:12px;color:hsl(var(--muted-foreground));">3 beds • 80 m²</div>
                </div>
              </div>
            </div>
            <button class="mapboxgl-popup-close-button" type="button" aria-label="Close popup"><span aria-hidden="true">×</span></button>
          </div>`;
      } else {
        harness.innerHTML = `
          <div class="leaflet-container" style="position:absolute;left:20px;top:20px;width:340px;height:200px;">
            <div class="leaflet-popup" style="position:absolute;left:10px;top:10px;">
              <div class="leaflet-popup-content-wrapper">
                <div class="leaflet-popup-content">
                  <a class="leaflet-popup-close-button" href="#close">×</a>
                  <div class="space-y-1">
                    <div class="font-semibold">Zürich, Enge</div>
                    <div class="text-app">Zürich, Switzerland</div>
                    <div class="text-app font-medium">CHF 1,200,000</div>
                    <a class="mt-1 inline-block text-app underline underline-offset-4" href="#details">Details</a>
                  </div>
                </div>
              </div>
              <div class="leaflet-popup-tip-container"><div class="leaflet-popup-tip"></div></div>
            </div>
          </div>`;
      }
      document.body.appendChild(harness);
    }, library);
  }

  /** What the browser really painted, and the ratios it really measured. */
  async function readPopup(
    page: Page,
  ): Promise<{
    mapbox: {
      surface: string;
      text: string;
      ink: string;
      note: string;
      tip: string;
      close: string;
      ratios: number[];
    };
    leaflet: { surface: string; text: string; tip: string; close: string; ratios: number[] };
  }> {
    return page.evaluate(() => {
      const parse = (value: string): [number, number, number] => {
        const match = value.match(/rgba?\(([^)]+)\)/);
        if (!match) return [0, 0, 0];
        const parts = match[1].split(/[,/]/).map((part) => Number.parseFloat(part.trim()));
        return [parts[0], parts[1], parts[2]];
      };
      const luminance = (rgb: [number, number, number]): number => {
        const channel = (value: number) => {
          const c = value / 255;
          return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
        };
        return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2]);
      };
      const ratio = (a: [number, number, number], b: [number, number, number]): number => {
        const first = luminance(a);
        const second = luminance(b);
        return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
      };
      const styleOf = (selector: string): CSSStyleDeclaration | null => {
        const element = document.querySelector(selector);
        return element ? getComputedStyle(element) : null;
      };

      const mapboxSurface = styleOf('.mapboxgl-popup-content');
      const mapboxPrice = styleOf('.mapboxgl-popup-content div[style*="chart-1-ink"]');
      const mapboxNote = styleOf('.mapboxgl-popup-content div[style*="muted-foreground"]');
      const mapboxTip = styleOf('.mapboxgl-popup-tip');
      const mapboxClose = styleOf('.mapboxgl-popup-close-button');
      const leafletSurface = styleOf('.leaflet-popup-content-wrapper');
      const leafletTip = styleOf('.leaflet-popup-tip');
      const leafletClose = styleOf('a.leaflet-popup-close-button');

      if (!mapboxSurface || !mapboxPrice || !mapboxNote || !mapboxTip || !mapboxClose) {
        throw new Error('the mapbox popup is not on the page');
      }
      if (!leafletSurface || !leafletTip || !leafletClose) {
        throw new Error('the leaflet popup is not on the page');
      }

      const mapboxBackground = parse(mapboxSurface.backgroundColor);
      const leafletBackground = parse(leafletSurface.backgroundColor);

      return {
        mapbox: {
          surface: mapboxSurface.backgroundColor,
          text: mapboxSurface.color,
          ink: mapboxPrice.color,
          note: mapboxNote.color,
          tip: mapboxTip.borderTopColor,
          close: mapboxClose.color,
          ratios: [
            ratio(parse(mapboxSurface.color), mapboxBackground),
            ratio(parse(mapboxPrice.color), mapboxBackground),
            ratio(parse(mapboxNote.color), mapboxBackground),
            ratio(parse(mapboxClose.color), mapboxBackground),
          ],
        },
        leaflet: {
          surface: leafletSurface.backgroundColor,
          text: leafletSurface.color,
          tip: leafletTip.backgroundColor,
          close: leafletClose.color,
          ratios: [
            ratio(parse(leafletSurface.color), leafletBackground),
            ratio(parse(leafletClose.color), leafletBackground),
          ],
        },
      };
    });
  }

  test('the popup of both libraries takes the surface of the theme, and the ink reads on it', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'one viewport is enough');

    await page.goto(artifactUrl(testInfo.config.rootDir));
    // The vendor stylesheets, loaded after the app's - the worst order.
    await page.addStyleTag({ content: vendorCss(testInfo.config.rootDir, 'mapbox-gl') });
    await page.addStyleTag({ content: vendorCss(testInfo.config.rootDir, 'leaflet') });

    const snapshot = (await page.evaluate(() => {
      const element = document.getElementById('design-system-tokens');
      return element ? JSON.parse(element.textContent ?? '{}') : {};
    })) as { light?: Record<string, string>; dark?: Record<string, string> };

    const failures: string[] = [];
    for (const theme of ['light', 'dark'] as const) {
      if (theme === 'dark') {
        await page.click('#ds-theme');
      }
      await openPopup(page, 'mapbox');
      await openPopup(page, 'leaflet');
      const reading = await readPopup(page);

      const declared = snapshot[theme] ?? {};
      const expected = (token: string): [number, number, number] =>
        declared[token] ? hslToRgb(declared[token]) : [0, 0, 0];
      const same = (a: [number, number, number], b: [number, number, number]): boolean =>
        Math.max(...a.map((channel, index) => Math.abs(channel - b[index]))) <= 2;

      const popover = expected('popover');
      const popoverForeground = expected('popover-foreground');
      const mutedForeground = expected('muted-foreground');
      const ink = expected('chart-1-ink');

      if (!same(parseRgb(reading.mapbox.surface), popover)) {
        failures.push(`${theme}: the mapbox popup paints ${reading.mapbox.surface}, not the popover`);
      }
      if (!same(parseRgb(reading.mapbox.text), popoverForeground)) {
        failures.push(`${theme}: the mapbox popup text is ${reading.mapbox.text}`);
      }
      if (!same(parseRgb(reading.mapbox.ink), ink)) {
        failures.push(`${theme}: the price in the mapbox popup is ${reading.mapbox.ink}`);
      }
      if (!same(parseRgb(reading.mapbox.note), mutedForeground)) {
        failures.push(`${theme}: the note in the mapbox popup is ${reading.mapbox.note}`);
      }
      if (!same(parseRgb(reading.mapbox.tip), popover)) {
        failures.push(`${theme}: the mapbox tip is ${reading.mapbox.tip}`);
      }
      if (!same(parseRgb(reading.mapbox.close), mutedForeground)) {
        failures.push(`${theme}: the mapbox close button is ${reading.mapbox.close}`);
      }
      if (!same(parseRgb(reading.leaflet.surface), popover)) {
        failures.push(`${theme}: the leaflet popup paints ${reading.leaflet.surface}, not the popover`);
      }
      if (!same(parseRgb(reading.leaflet.text), popoverForeground)) {
        failures.push(`${theme}: the leaflet popup text is ${reading.leaflet.text}`);
      }
      if (!same(parseRgb(reading.leaflet.tip), popover)) {
        failures.push(`${theme}: the leaflet tip is ${reading.leaflet.tip}`);
      }
      if (!same(parseRgb(reading.leaflet.close), mutedForeground)) {
        failures.push(`${theme}: the leaflet close button is ${reading.leaflet.close}`);
      }

      for (const value of [...reading.mapbox.ratios, ...reading.leaflet.ratios]) {
        if (value < TEXT_FLOOR) {
          failures.push(`${theme}: a text of the popup reads ${value.toFixed(2)}:1`);
        }
      }
    }
    expect(failures).toEqual([]);
  });
});
