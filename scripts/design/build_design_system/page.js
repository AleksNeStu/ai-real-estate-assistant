'use strict';

/**
 * The static page of the artifact.
 *
 * The page is plain HTML: the palette, the type scale, the measures and the
 * primitives, all resolved from the code.
 */

const { hslToHex } = require('./color');

const escapeHtml = (value) =>
  String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

/** The roles the design gives the token groups (DESIGN.md §2). */
const TOKEN_GROUPS = [
  {
    title: 'Chrome',
    note: 'The zinc scale: backgrounds, borders, text.',
    tokens: ['background', 'foreground', 'card', 'card-foreground', 'popover', 'popover-foreground', 'muted', 'muted-foreground', 'secondary', 'secondary-foreground', 'accent', 'accent-foreground', 'border', 'input', 'ring'],
  },
  {
    title: 'The action',
    note: 'One teal, the single primary action of a screen — and the focus ring.',
    tokens: ['primary', 'primary-foreground', 'action', 'action-foreground'],
  },
  {
    title: 'Meaning',
    note: 'Status colours carry meaning, never decoration.',
    tokens: ['success', 'success-foreground', 'warning', 'warning-foreground', 'warning-surface', 'info', 'info-foreground', 'caution', 'caution-foreground', 'critical', 'critical-foreground', 'destructive', 'destructive-foreground'],
  },
  {
    title: 'Series',
    note: 'One slot per series, so a chart and a category list draw from the same set. The ink of a series is its TEXT colour - the ramp itself stays a series colour.',
    tokens: ['chart-1', 'chart-2', 'chart-3', 'chart-4', 'chart-5', 'chart-6', 'chart-7', 'chart-8', 'chart-1-ink', 'chart-2-ink', 'chart-3-ink', 'chart-4-ink', 'chart-5-ink', 'chart-6-ink', 'chart-7-ink', 'chart-8-ink', 'chart-7-foreground'],
  },
];

/** The foreground/surface pairs the design has to keep legible. */
const CONTRAST_PAIRS = [
  ['foreground', 'background', 'Body text on the page'],
  ['foreground', 'card', 'Body text on a card'],
  ['foreground', 'muted', 'Body text on the muted panel'],
  ['muted-foreground', 'background', 'The annotation voice on the page'],
  ['muted-foreground', 'muted', 'The annotation voice on the muted panel'],
  ['primary-foreground', 'primary', 'Text on the zinc primary'],
  ['action-foreground', 'action', 'Text on the teal action'],
  ['destructive-foreground', 'destructive', 'Text on the destructive colour'],
  ['success-foreground', 'success', 'Text on the success colour'],
  ['warning-foreground', 'warning', 'Text on the warning colour'],
  ['info-foreground', 'info', 'Text on the info colour'],
  ['caution-foreground', 'caution', 'Text on the caution colour'],
  ['critical-foreground', 'critical', 'Text on the critical colour'],
  ['chart-7-foreground', 'chart-7', 'Text on the chart-7 chip'],
  ['chart-1-ink', 'background', 'The chart-1 ink on the page'],
  ['chart-2-ink', 'background', 'The chart-2 ink on the page'],
  ['chart-3-ink', 'background', 'The chart-3 ink on the page'],
  ['chart-4-ink', 'background', 'The chart-4 ink on the page'],
  ['chart-5-ink', 'background', 'The chart-5 ink on the page'],
  ['chart-6-ink', 'background', 'The chart-6 ink on the page'],
  ['chart-7-ink', 'background', 'The chart-7 ink on the page'],
  ['chart-8-ink', 'background', 'The chart-8 ink on the page'],
  ['ring', 'background', 'The focus ring on the page'],
];

/** The classes the page uses for its own chrome. */
const PAGE_CLASSES = [
  'max-w-app', 'mx-auto', 'px-5', 'py-8', 'text-annot', 'text-app', 'text-body', 'text-h3',
  'text-title', 'text-muted-foreground', 'text-foreground', 'bg-background', 'bg-muted',
  'bg-card', 'bg-action', 'text-action-foreground', 'border', 'border-border', 'rounded-md',
  'rounded-lg', 'rounded-full', 'font-mono', 'font-sans', 'font-semibold', 'grid', 'gap-2',
  'gap-3', 'gap-4', 'gap-6', 'flex', 'flex-col', 'flex-wrap', 'items-center', 'items-baseline',
  'justify-between', 'justify-end', 'justify-start', 'w-full', 'h-2', 'h-4', 'h-8', 'w-8',
  'w-10', 'w-12', 'w-16', 'w-20', 'w-24', 'w-32', 'w-40', 'w-48', 'w-64', 'size-4', 'mb-1',
  'mb-2', 'mb-4', 'mb-6', 'mt-2', 'mt-4', 'mt-8', 'pt-2', 'pb-2', 'py-2', 'py-4', 'px-2',
  'px-3', 'px-4', 'truncate', 'whitespace-nowrap', 'uppercase', 'tracking-wide', 'tracking-tight',
  'leading-4', 'leading-5', 'leading-6', 'opacity-50', 'opacity-60', 'opacity-80', 'max-w-sm',
  'max-w-xs', 'max-w-md', 'max-w-lg', 'max-w-2xl', 'max-w-none', 'min-w-0', 'flex-1',
  'grid-cols-2', 'grid-cols-3', 'grid-cols-4', 'sm:grid-cols-2', 'sm:grid-cols-3',
  'md:grid-cols-4', 'overflow-x-auto', 'relative', 'sticky', 'top-0', 'z-10', 'shadow-sm',
  'shadow-md', 'bg-transparent', 'border-transparent', 'text-left', 'text-center',
];

function pageShell({ title, style, body, snapshot, lightScope }) {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escapeHtml(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@100..900&family=Geist+Mono:wght@100..900&display=swap" rel="stylesheet">
<style>
/* The runtime font variables of the product, stood in for: next/font sets
   them on <body> at runtime, which a static page cannot do. */
:root { --font-geist-sans: "Geist", sans-serif; --font-geist-mono: "Geist Mono", monospace; }
</style>
<style>
${style}
</style>
<style>
/* The chrome of the artifact itself - not part of the design system. */
.ds-shell { max-width: 1100px; margin-inline: auto; padding: 2rem 1.25rem 6rem; }
.ds-top { position: sticky; top: 0; z-index: 10; background: hsl(var(--background)); border-bottom: 1px solid hsl(var(--border)); }
.ds-table { width: 100%; border-collapse: collapse; }
.ds-table th, .ds-table td { text-align: left; padding: 0.5rem 0.75rem; border-bottom: 1px solid hsl(var(--border)); vertical-align: top; }
.ds-table th { font-weight: 600; }
.ds-swatch { display: inline-block; width: 2.75rem; height: 1.75rem; border-radius: 4px; border: 1px solid hsl(var(--border)); vertical-align: middle; }
.ds-code { font-family: var(--font-geist-mono), ui-monospace, monospace; font-size: 12px; }
.ds-section { margin-top: 3rem; }
.ds-section > h2 { font-size: 20px; font-weight: 600; letter-spacing: -0.02em; }
.ds-section > p { color: hsl(var(--muted-foreground)); font-size: 14px; margin-top: 0.25rem; }
.ds-card { border: 1px solid hsl(var(--border)); border-radius: 8px; padding: 1rem; }
.ds-dark-cell { color-scheme: dark; }
/* The palette shows both themes side by side, so each swatch carries the
   theme it belongs to: the light one is pinned to the light tokens, the
   dark one to the dark tokens - whatever the page itself is showing. */
.ds-light { ${lightScope} }
/* Radix positions its panel with a floating wrapper; a static page has no
   layout engine for it, so the panel is put back into the flow. */
.ds-popper [data-radix-popper-content-wrapper] { position: static !important; transform: none !important; left: auto !important; top: auto !important; min-width: 0 !important; }
.ds-modal dialog { display: block; position: static; margin: 0; max-height: none; width: 100%; max-width: 28rem; border: 1px solid hsl(var(--border)); border-radius: 8px; }
.ds-modal dialog::backdrop { display: none; }
.ds-measure { border: 1px dashed hsl(var(--border)); background: hsl(var(--muted)); }
/* The ink samples: the text of a series, painted on the surface it stands
   on. The chip carries the ramp's own /10 tint - that is the surface the
   number in a factor card is painted on. */
.ds-ink { padding: 0.25rem 0.5rem; border-radius: 4px; border: 1px solid hsl(var(--border)); }
</style>
</head>
<body class="bg-background text-foreground font-sans">
${body}
<script type="application/json" id="design-system-tokens">
${JSON.stringify(snapshot, null, 2)}
</script>
</body>
</html>
`;
}

/** The body of the page. */
function renderPage({ tokens, rendered }) {
  const parts = [];

  parts.push(`<header class="ds-top">
  <div class="ds-shell flex items-center justify-between py-3">
    <div>
      <div class="text-app font-semibold">Design System</div>
      <div class="ds-code text-muted-foreground">AI Real Estate Assistant · built from apps/web/src/app/globals.css</div>
    </div>
    <button type="button" id="ds-theme" class="rounded-md border border-border px-3 py-1.5 text-app hover:bg-accent">Dark</button>
  </div>
</header>`);

  parts.push(`<main class="ds-shell">`);

  parts.push(`<section class="ds-section">
  <h2>Palette</h2>
  <p>Every colour of the product, in both themes, resolved from the token values in <span class="ds-code">globals.css</span>. The dark cell is the same token under the <span class="ds-code">.dark</span> class - the mechanism the application itself uses.</p>
  ${TOKEN_GROUPS.map((group) => {
    const rows = group.tokens
      .filter((token) => tokens.light[token] !== undefined)
      .map((token) => {
        const lightHex = hslToHex(tokens.light[token]);
        const darkHex = tokens.dark[token] ? hslToHex(tokens.dark[token]) : null;
        const lightClass = `bg-${token}`;
        const darkClass = `bg-${token}`;
        // The raw value is the token's own text. When the dark theme declares
        // a different one, both are printed - a single value beside two
        // swatches that differ would read as the truth about both.
        const darkValue = tokens.dark[token];
        const valueCell = darkValue && darkValue !== tokens.light[token]
          ? `<span class="ds-code text-muted-foreground">${tokens.light[token]}</span>` +
            `<br><span class="ds-code text-muted-foreground">${darkValue}</span>`
          : `<span class="ds-code text-muted-foreground">${tokens.light[token]}</span>`;
        return `<tr>
  <td class="ds-code">--${token}</td>
  <td><span class="ds-swatch ds-light ${lightClass}" title="${lightClass}"></span> <span class="ds-code">${lightHex || ''}</span></td>
  <td class="ds-dark-cell"><span class="ds-swatch dark" style="background-color: hsl(var(--${token}))" title="${darkClass} in the dark theme"></span> <span class="ds-code">${darkHex || ''}</span></td>
  <td class="ds-code">${valueCell}</td>
</tr>`;
      })
      .join('\n');
    return `<div class="mt-6">
  <h3 class="text-h3 font-semibold">${escapeHtml(group.title)}</h3>
  <p class="text-annot text-muted-foreground">${escapeHtml(group.note)}</p>
  <table class="ds-table mt-3">
    <thead><tr><th>Token</th><th>Light</th><th>Dark</th><th>Value (light / dark)</th></tr></thead>
    <tbody>
${rows}
    </tbody>
  </table>
</div>`;
  }).join('\n')}
</section>`);

  parts.push(`<section class="ds-section">
  <h2>The series and its ink</h2>
  <p>A series colour is a series colour: the legend swatch, the chart stroke, the chart fill. It is not a text colour - in the light theme the ramp read 3.15 on the page for chart-3 and 2.86 for chart-7, under the 4.5 a text needs, and 2.83 and 2.60 on its own /10 tint. So every series carries an INK: the same hue, darkened until it clears AA on the surface it stands on. Below is the ink of each series, on the page, on the muted panel, and on its own /10 tint - the chip a number is painted on.</p>
  <div class="mt-4 grid grid-cols-2 gap-4">
${[1, 2, 3, 4, 5, 6, 7, 8]
  .map(
    (slot) => `    <div data-series="chart-${slot}">
      <div class="ds-code text-muted-foreground">--chart-${slot}-ink</div>
      <div class="mt-1 flex flex-wrap gap-2">
        <span class="ds-ink text-chart-${slot}-ink" data-surface="page">Safety 84</span>
        <span class="ds-ink bg-muted text-chart-${slot}-ink" data-surface="muted">Safety 84</span>
        <span class="ds-ink bg-chart-${slot}/10 text-chart-${slot}-ink" data-surface="tint">Safety 84</span>
      </div>
    </div>`
  )
  .join('\n')}
  </div>
</section>`);

  parts.push(`<section class="ds-section">
  <h2>Type scale</h2>
  <p>Micro to display. The sizes, the line heights and the tracking come from the <span class="ds-code">--text-*</span> tokens of the theme block.</p>
  <table class="ds-table mt-3">
    <thead><tr><th>Token</th><th>Size</th><th>Line height</th><th>Tracking</th><th>Sample</th></tr></thead>
    <tbody>
${tokens.type
  .map(
    (entry) => `  <tr>
    <td class="ds-code">--${entry.name}</td>
    <td class="ds-code">${escapeHtml(entry.size)}</td>
    <td class="ds-code">${escapeHtml(entry.lineHeight)}</td>
    <td class="ds-code">${escapeHtml(entry.letterSpacing)}</td>
    <td class="text-${entry.name.replace(/^text-/, '')}">The register says 3 480 zł/m²</td>
  </tr>`
  )
  .join('\n')}
    </tbody>
  </table>
</section>`);

  parts.push(`<section class="ds-section">
  <h2>Measures</h2>
  <p>A page takes its width from <span class="ds-code">max-w-page</span>, <span class="ds-code">max-w-app</span> or <span class="ds-code">max-w-read</span> - never from an ad-hoc pixel value.</p>
  <div class="mt-4 flex flex-col gap-3">
${['page', 'app', 'read']
  .map((name) => {
    const value = tokens.light[`measure-${name}`];
    return `  <div>
    <div class="ds-code text-muted-foreground">--measure-${name}: ${escapeHtml(value || '')} · max-w-${name}</div>
    <div class="ds-measure h-6" style="width: ${escapeHtml(value || '0')}"></div>
  </div>`;
  })
  .join('\n')}
  </div>
  <h3 class="mt-6 text-h3 font-semibold">Radius</h3>
  <div class="mt-3 flex flex-wrap items-end gap-4">
${tokens.radius
  .map((entry) => {
    const utility = entry.name === 'radius' ? 'rounded' : `rounded-${entry.name.replace(/^radius-/, '')}`;
    return `  <div class="text-center">
    <div class="${utility} h-12 w-12 border border-border bg-muted"></div>
    <div class="ds-code text-muted-foreground mt-1">${escapeHtml(entry.name)}</div>
    <div class="ds-code text-muted-foreground">${escapeHtml(entry.value)}</div>
  </div>`;
  })
  .join('\n')}
  </div>
</section>`);

  parts.push(`<section class="ds-section">
  <h2>Components</h2>
  <p>The ${rendered.length} primitives of <span class="ds-code">apps/web/src/components/ui</span>, server-rendered from the real source - every class string below is the class string the product renders.</p>
  <div class="mt-6 flex flex-col gap-6">
${rendered
  .map(
    (preview) => `  <div class="ds-card">
    <div class="flex items-baseline justify-between">
      <h3 class="text-h3 font-semibold">${escapeHtml(preview.title)}</h3>
      <span class="ds-code text-muted-foreground">components/ui/${preview.id}.tsx</span>
    </div>
    ${preview.note ? `<p class="text-annot text-muted-foreground mt-1">${escapeHtml(preview.note)}</p>` : ''}
    <div class="ds-popper mt-4">${preview.html}</div>
  </div>`
  )
  .join('\n')}
  </div>
</section>`);

  parts.push(`</main>`);

  parts.push(`<script>
(function () {
  var button = document.getElementById('ds-theme');
  var root = document.documentElement;
  function apply(dark) {
    root.classList.toggle('dark', dark);
    button.textContent = dark ? 'Light' : 'Dark';
  }
  apply(false);
  button.addEventListener('click', function () {
    apply(!root.classList.contains('dark'));
  });
})();
</script>`);

  return parts.join('\n');
}

module.exports = { escapeHtml, TOKEN_GROUPS, CONTRAST_PAIRS, PAGE_CLASSES, pageShell, renderPage };
