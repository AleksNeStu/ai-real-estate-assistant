'use strict';

/**
 * The build of the design-system artifact.
 *
 * It reads the tokens from the code, renders every primitive from the real
 * component source, compiles the CSS Tailwind compiles for the page, and
 * writes the page and its README.
 */

const fs = require('fs');
const path = require('path');

const { ROOT, OUT_DIR, OUT_HTML, OUT_README, UI_DIR, req } = require('./paths');
const { readTokens } = require('./tokens');
const { compileCss } = require('./css');
const { primitivePreviews } = require('./preview');
const { PAGE_CLASSES, pageShell, renderPage } = require('./page');
const { renderReadme } = require('./readme');

async function build() {
  const tokens = readTokens();
  const previews = primitivePreviews();

  // Every primitive file has to be covered: a preview that goes missing is a
  // silent hole in the artifact.
  const files = fs
    .readdirSync(UI_DIR)
    .filter((name) => name.endsWith('.tsx'))
    .sort();
  const covered = new Set(previews.map((preview) => `${preview.id}.tsx`));
  const missing = files.filter((file) => !covered.has(file));
  if (missing.length) {
    throw new Error(`No preview for: ${missing.join(', ')}`);
  }

  const { renderToStaticMarkup } = req('react-dom/server');
  const rendered = previews.map((preview) => ({
    ...preview,
    html: renderToStaticMarkup(preview.render()),
  }));

  // The classes the previews carry, so the compiler emits exactly them.
  const candidates = new Set(PAGE_CLASSES);
  for (const preview of rendered) {
    for (const match of preview.html.matchAll(/class="([^"]*)"/g)) {
      for (const className of match[1].split(/\s+/)) {
        if (className) candidates.add(className);
      }
    }
  }
  for (const token of Object.keys(tokens.light)) {
    if (/^(background|foreground|card|popover|primary|secondary|muted|accent|destructive|action|success|warning|warning-surface|info|caution|critical|chart-\d|chart-7-foreground|border|input|ring)/.test(token)) {
      candidates.add(`bg-${token}`);
    }
  }
  // The ink of a series and the chip it stands on: the text utility and the
  // ramp's own tenth, which is what a factor card paints behind the number.
  for (let slot = 1; slot <= 8; slot += 1) {
    candidates.add(`text-chart-${slot}-ink`);
    candidates.add(`bg-chart-${slot}/10`);
  }
  for (const entry of tokens.type) {
    candidates.add(`text-${entry.name.replace(/^text-/, '')}`);
  }
  for (const entry of tokens.radius) {
    const utility = entry.name === 'radius' ? 'rounded' : `rounded-${entry.name.replace(/^radius-/, '')}`;
    candidates.add(utility);
  }
  candidates.add('max-w-page');
  candidates.add('max-w-app');
  candidates.add('max-w-read');
  for (let step = 1; step <= 10; step += 1) candidates.add(`p-${step}`);

  const css = await compileCss(candidates);

  // The snapshot the drift checker reads back out of the built page.
  const snapshot = {
    generated_from: 'apps/web/src/app/globals.css',
    light: tokens.light,
    dark: tokens.dark,
    theme: tokens.theme,
  };

  // The light theme, pinned as a scope: the palette shows both themes at
  // once, so the light swatches have to keep the light values even when the
  // page itself is in the dark theme.
  const lightScope = Object.entries(tokens.light)
    .map(([name, value]) => `--${name}: ${value};`)
    .join(' ');

  const body = renderPage({ tokens, rendered });
  const html = pageShell({
    title: 'Design System — AI Real Estate Assistant',
    style: css,
    body,
    snapshot,
    lightScope,
  });

  fs.mkdirSync(OUT_DIR, { recursive: true });
  // The compiled CSS carries trailing spaces of its own, and the repository
  // strips them on commit - so the page is stripped here too, otherwise the
  // artifact and its generator would disagree on every build.
  fs.writeFileSync(OUT_HTML, html.replace(/[ \t]+$/gm, ''), 'utf8');
  fs.writeFileSync(OUT_README, renderReadme({ tokens, rendered }).replace(/[ \t]+$/gm, ''), 'utf8');

  const bytes = Buffer.byteLength(html, 'utf8');
  console.log(`design system artifact written`);
  console.log(`  ${path.relative(ROOT, OUT_HTML)}  ${bytes} bytes`);
  console.log(`  ${path.relative(ROOT, OUT_README)}`);
  console.log(`  ${rendered.length} primitives, ${tokens.type.length} type sizes, ${Object.keys(tokens.light).length} tokens`);
}

module.exports = { build };
