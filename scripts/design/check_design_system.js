#!/usr/bin/env node
'use strict';

/**
 * Check the Design System artifact against the code it claims to show.
 *
 * The artifact is a published surface: once it is committed, it can drift from
 * the tokens and the components it was built from. This checker reads the
 * BUILT page back - not the snapshot it carries, the CSS it actually ships -
 * and compares it with the token file.
 *
 * It reports, and does not fix:
 *
 *   - every token whose value differs between `globals.css` and the page;
 *   - every token the page carries and the code does not, and the other way
 *     round;
 *   - the four tokens the design names as its anchors - primary, background,
 *     foreground, radius - in both themes;
 *   - a primitive that the page does not preview;
 *   - the Do/Don't table of the README against the one in `DESIGN.md`.
 *
 * Zero arguments (Rule 249). Exit code 0 means no drift, 1 means drift.
 *
 *     node scripts/design/check_design_system.js
 */

const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..', '..');
const TOKENS_FILE = path.join(ROOT, 'apps', 'web', 'src', 'app', 'globals.css');
const ARTIFACT = path.join(ROOT, 'docs', 'design-system', 'index.html');
const README = path.join(ROOT, 'docs', 'design-system', 'README.md');
const DESIGN_MD = path.join(ROOT, 'DESIGN.md');

/** The tokens the design names as its anchors. */
const ANCHORS = ['primary', 'background', 'foreground', 'radius'];

/* ------------------------------------------------------------------ *
 * Reading CSS
 * ------------------------------------------------------------------ */

/**
 * Every block of a CSS file whose header matches, with its declarations.
 *
 * The blocks are found by a header pattern, so the same reader works for the
 * token file and for the compiled stylesheet inside the artifact.
 */
function blocksOf(css, header) {
  const found = [];
  const re = new RegExp(header.source, header.flags.includes('g') ? header.flags : `${header.flags}g`);
  let match = re.exec(css);
  while (match) {
    const open = css.indexOf('{', match.index);
    if (open < 0) break;
    let depth = 1;
    let cursor = open + 1;
    while (cursor < css.length && depth > 0) {
      if (css[cursor] === '{') depth += 1;
      else if (css[cursor] === '}') depth -= 1;
      cursor += 1;
    }
    found.push({ index: match.index, body: css.slice(open + 1, cursor - 1) });
    match = re.exec(css);
  }
  return found;
}

/** The `--name: value` declarations of a block body. */
function declarationsOf(body) {
  const out = {};
  const re = /--([a-z0-9-]+):\s*([^;{}]+);/g;
  let match = re.exec(body);
  while (match) {
    out[match[1]] = match[2].trim().replace(/\s+/g, ' ');
    match = re.exec(body);
  }
  return out;
}

/**
 * The theme blocks of a stylesheet.
 *
 * A compiled stylesheet carries the product's `:root` block AND the Tailwind
 * theme's own `:root, :host` block; the one that holds the product's tokens
 * is the one that carries `--background`.
 */
function themesOf(css, selector) {
  const blocks = blocksOf(css, selector).map((block) => declarationsOf(block.body));
  const theme = blocks.find((declarations) => declarations.background !== undefined);
  return theme || {};
}

/* ------------------------------------------------------------------ *
 * The comparison
 * ------------------------------------------------------------------ */

/** The differences between two token tables. */
function diffTables(expected, actual) {
  const drift = [];
  for (const [name, value] of Object.entries(expected)) {
    if (!(name in actual)) {
      drift.push({ token: name, kind: 'missing in the artifact', expected: value, actual: null });
      continue;
    }
    if (actual[name] !== value) {
      drift.push({ token: name, kind: 'value changed', expected: value, actual: actual[name] });
    }
  }
  for (const name of Object.keys(actual)) {
    if (!(name in expected)) {
      drift.push({ token: name, kind: 'not in the token file', expected: null, actual: actual[name] });
    }
  }
  return drift;
}

/**
 * The body of a `##` section - from its heading to the next `##` heading.
 *
 * The section ends at the next heading, not at the end of the file: the README
 * carries the Do/Don't table and then a contrast table, and a reader that runs
 * to the end of the file counts the contrast table's rows as Do/Don't rows.
 */
function sectionOf(markdown, heading) {
  const match = heading.exec(markdown);
  if (!match) return null;
  const body = markdown.slice(match.index + match[0].length);
  const next = /^##\s/m.exec(body);
  return next ? body.slice(0, next.index) : body;
}

/** The Do/Don't rows of a markdown table. */
function rowsOf(section) {
  if (!section) return [];
  const rows = [];
  for (const line of section.split('\n')) {
    const match = /^\|\s*(.+?)\s*\|\s*(.+?)\s*\|$/.exec(line);
    if (!match) continue;
    const [do_, dont] = [match[1], match[2]];
    if (do_ === 'Do' || do_.startsWith('---')) continue;
    rows.push([do_, dont]);
  }
  return rows;
}

/** The Do/Don't table of DESIGN.md. */
function doAndDontOf(markdown) {
  return rowsOf(sectionOf(markdown, /^##\s+9\.\s+.*$/m));
}

/** The Do/Don't table of the artifact's README. */
function readmeDoAndDont(markdown) {
  return rowsOf(sectionOf(markdown, /^##\s+Do and don't\s*$/m));
}

/* ------------------------------------------------------------------ *
 * The check
 * ------------------------------------------------------------------ */

function check() {
  const findings = [];

  if (!fs.existsSync(ARTIFACT)) {
    console.error(`The artifact is missing: ${path.relative(ROOT, ARTIFACT)}`);
    console.error('Build it: node scripts/design/build_design_system.js');
    return 1;
  }

  const html = fs.readFileSync(ARTIFACT, 'utf8');
  const css = fs.readFileSync(TOKENS_FILE, 'utf8');

  // The stylesheet the artifact SHIPS - read back out of the built page.
  const styles = [...html.matchAll(/<style>([\s\S]*?)<\/style>/g)].map((match) => match[1]);
  const artifactCss = styles.join('\n');

  // 1. The theme blocks of the page against the theme blocks of the code.
  const codeLight = themesOf(css, /:root\s*\{/);
  const codeDark = themesOf(css, /(?:^|\n)\.dark\s*\{/);
  const pageLight = themesOf(artifactCss, /:root\s*\{/);
  const pageDark = themesOf(artifactCss, /(?:^|\n)\.dark\s*\{/);

  const lightDrift = diffTables(codeLight, pageLight);
  const darkDrift = diffTables(codeDark, pageDark);

  // 2. The theme block of the code - the type scale, the radius, the
  //    measures - against the snapshot the page carries.
  const snapshotMatch = /<script type="application\/json" id="design-system-tokens">([\s\S]*?)<\/script>/.exec(html);
  let themeDrift = [];
  if (!snapshotMatch) {
    findings.push('The artifact carries no token snapshot.');
  } else {
    let snapshot;
    try {
      snapshot = JSON.parse(snapshotMatch[1]);
    } catch (error) {
      findings.push(`The token snapshot of the artifact does not parse: ${error.message}`);
    }
    if (snapshot) {
      themeDrift = diffTables(snapshot.theme || {}, codeThemeOf(css));
      const snapshotLight = diffTables(codeLight, snapshot.light || {});
      const snapshotDark = diffTables(codeDark, snapshot.dark || {});
      lightDrift.push(...snapshotLight);
      darkDrift.push(...snapshotDark);
    }
  }

  // 3. The anchors, in both themes.
  const anchors = [];
  for (const token of ANCHORS) {
    for (const [theme, code, page] of [
      ['light', codeLight, pageLight],
      ['dark', codeDark, pageDark],
    ]) {
      if (code[token] === undefined) continue;
      anchors.push({
        token,
        theme,
        code: code[token],
        page: page[token],
        same: code[token] === page[token],
      });
    }
  }

  // 4. Every primitive previewed.
  const uiDir = path.join(ROOT, 'apps', 'web', 'src', 'components', 'ui');
  const primitives = fs
    .readdirSync(uiDir)
    .filter((name) => name.endsWith('.tsx'))
    .sort();
  const missing = primitives.filter((name) => !html.includes(`components/ui/${name}`));

  // 5. The Do/Don't of the README against the one in DESIGN.md.
  const designMd = fs.existsSync(DESIGN_MD) ? fs.readFileSync(DESIGN_MD, 'utf8') : null;
  const readme = fs.existsSync(README) ? fs.readFileSync(README, 'utf8') : null;
  const doAndDontDrift = [];
  if (designMd && readme) {
    const fromDesign = doAndDontOf(designMd);
    const fromReadme = readmeDoAndDont(readme);
    if (fromDesign.length && fromReadme.length !== fromDesign.length) {
      doAndDontDrift.push(
        `the README carries ${fromReadme.length} Do/Don't rows, DESIGN.md carries ${fromDesign.length}`
      );
    }
    for (let index = 0; index < Math.max(fromDesign.length, fromReadme.length); index += 1) {
      const a = fromDesign[index] || [];
      const b = fromReadme[index] || [];
      if (a[0] !== b[0] || a[1] !== b[1]) {
        doAndDontDrift.push(`row ${index + 1}: DESIGN.md says "${a[0] || '—'}" / "${a[1] || '—'}", the README says "${b[0] || '—'}" / "${b[1] || '—'}"`);
      }
    }
  }

  /* --- the report --- */

  console.log(`design system: ${path.relative(ROOT, ARTIFACT)}`);
  console.log(`  ${(Buffer.byteLength(html, 'utf8') / 1024).toFixed(1)} kB, ${primitives.length} primitives, ${Object.keys(codeLight).length} tokens`);

  console.log('\nanchors');
  for (const anchor of anchors) {
    const mark = anchor.same ? 'ok  ' : 'DRIFT';
    console.log(
      `  ${mark} --${anchor.token} (${anchor.theme}): ${anchor.code}${anchor.same ? '' : `  → the page says ${anchor.page}`}`
    );
  }

  const allDrift = [
    ...lightDrift.map((d) => ({ ...d, theme: 'light' })),
    ...darkDrift.map((d) => ({ ...d, theme: 'dark' })),
    ...themeDrift.map((d) => ({ ...d, theme: 'theme' })),
  ];

  console.log('\ndrift');
  if (!allDrift.length) {
    console.log('  none - every token of the code is the token of the page');
  } else {
    for (const drift of allDrift) {
      console.log(`  ${drift.theme}: --${drift.token} ${drift.kind}: ${drift.expected ?? '—'} → ${drift.actual ?? '—'}`);
    }
  }

  console.log('\npreviews');
  if (!missing.length) {
    console.log(`  all ${primitives.length} primitives are previewed`);
  } else {
    for (const name of missing) console.log(`  MISSING preview for ${name}`);
  }

  console.log('\ndo and don\'t');
  if (!designMd) {
    console.log('  DESIGN.md is not present - the comparison was skipped');
  } else if (!doAndDontDrift.length) {
    console.log('  the README carries the table of DESIGN.md');
  } else {
    for (const line of doAndDontDrift) console.log(`  DRIFT: ${line}`);
  }

  const drifted =
    allDrift.length > 0 ||
    missing.length > 0 ||
    doAndDontDrift.length > 0 ||
    findings.length > 0 ||
    anchors.some((anchor) => !anchor.same);

  for (const finding of findings) console.log(`\n${finding}`);

  console.log(`\n${drifted ? 'DRIFT' : 'no drift'}`);
  return drifted ? 1 : 0;
}

/** The `@theme inline` block of the token file. */
function codeThemeOf(css) {
  const match = /@theme inline\s*\{/.exec(css);
  if (!match) return {};
  const open = css.indexOf('{', match.index);
  let depth = 1;
  let cursor = open + 1;
  while (cursor < css.length && depth > 0) {
    if (css[cursor] === '{') depth += 1;
    else if (css[cursor] === '}') depth -= 1;
    cursor += 1;
  }
  return declarationsOf(css.slice(open + 1, cursor - 1));
}

process.exit(check());
