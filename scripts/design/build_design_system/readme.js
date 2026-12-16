'use strict';

/**
 * The README of the artifact.
 *
 * It carries the Do/Don't of the design and the measured contrast of the
 * token pairs the design has to keep legible.
 */

const { contrast } = require('./color');
const { CONTRAST_PAIRS } = require('./page');

/**
 * The Do/Don't of the design, as the artifact carries it.
 *
 * `DESIGN.md` is the source of truth and it is not tracked by this
 * repository, so the rows live here as well; `check_design_system.js`
 * compares the two and reports the drift.
 */
const DO_AND_DONT = [
  ['One teal action per screen', 'Two teal buttons side by side'],
  ['Numbers, prices, routes in mono', 'Mono labels, caps eyebrows'],
  ['Ledger rows for lists', 'A grid of identical cards for a list'],
  ['`max-w-page` / `app` / `read` for the width', '`max-w-[1100px]` written in a page'],
  ['`text-label`, `text-app`', '`text-[13px]`, `text-[14px]`'],
  ['Tokens and utilities', 'Hex literals, the raw Tailwind palette (`bg-gray-500`)'],
  ['The ink of a series for its text', 'The series colour as text'],
  ['A serifless, weight-driven hierarchy', 'Cinzel or any decorative face'],
  ['A page column through `pageShellClass()` / `PageShell`', '`max-w-*` and padding hand-written in a page'],
  ['The same `px-6` gutter as the top bar, at every width', '`px-4 md:px-6` - a narrower gutter on a phone'],
  ['Scroll reveal on a `Section reveal`, once', 'Fade-up on every section, or on the hero, a price, a limit'],
];

function renderReadme({ tokens, rendered }) {
  const rows = [];
  for (const [foreground, surface, note] of CONTRAST_PAIRS) {
    for (const theme of ['light', 'dark']) {
      const table = tokens[theme];
      if (!table[foreground] || !table[surface]) continue;
      const ratio = contrast(table[foreground], table[surface]);
      if (ratio === null) continue;
      rows.push({
        theme,
        pair: `--${foreground} on --${surface}`,
        note,
        ratio: ratio.toFixed(2),
        normal: ratio >= 4.5,
        large: ratio >= 3,
      });
    }
  }

  return `# Design System

The artifact of this repository: **[\`index.html\`](index.html)** — a static page
that shows the design system as the code implements it.

- **Palette** — every token of \`apps/web/src/app/globals.css\`, in both themes.
- **Type scale** — micro to display, with the real sizes, line heights and tracking.
- **Measures** — \`page\` (1248), \`app\` (1100), \`read\` (760), and the radius scale.
- **Components** — the ${rendered.length} primitives of \`apps/web/src/components/ui\`,
  server-rendered from the real source.

Open the file in a browser; it needs no server and no build.

## Where it comes from

The page carries the CSS compiled by Tailwind from the product's own
\`globals.css\`, and its previews are server-rendered from the real component
files. A token or a class that changes in the code changes in the artifact on
the next build — nothing in the page is written by hand.

## How to rebuild it

\`\`\`bash
node scripts/design/build_design_system.js
\`\`\`

## How to check it for drift

\`\`\`bash
node scripts/design/check_design_system.js
\`\`\`

The checker reads the built page back, compares its tokens with the ones in
\`globals.css\`, and compares the Do/Don't below with the one in \`DESIGN.md\`.

## Do and don't

| Do | Don't |
|---|---|
${DO_AND_DONT.map(([do_, dont]) => `| ${do_} | ${dont} |`).join('\n')}

## The pairs that pass AA

WCAG 2.2 AA is 4.5:1 for body text and 3:1 for large text and UI. Measured on
the token values, in both themes:

| Theme | Pair | Ratio | Body text (4.5:1) | Large text (3:1) |
|---|---|---|---|---|
${rows
  .map(
    (row) =>
      `| ${row.theme} | \`${row.pair}\` | ${row.ratio}:1 | ${row.normal ? 'pass' : 'fail'} | ${row.large ? 'pass' : 'fail'} |`
  )
  .join('\n')}
`;
}

module.exports = { DO_AND_DONT, renderReadme };
