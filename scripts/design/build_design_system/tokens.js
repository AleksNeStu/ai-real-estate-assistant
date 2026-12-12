'use strict';

/**
 * The token file of the product, read from the code.
 *
 * `light` and `dark` are the two theme blocks of `globals.css`; `theme` is the
 * `@theme inline` block, where the type scale, the radius scale and the
 * measures are declared.
 */

const fs = require('fs');

const { TOKENS_FILE } = require('./paths');

/** The body of a CSS block, from its header to the closing brace. */
function blockBody(css, header) {
  const match = header.exec(css);
  if (!match) return '';
  const open = css.indexOf('{', match.index);
  const close = css.indexOf('\n}', open);
  return close < 0 ? css.slice(open + 1) : css.slice(open + 1, close);
}

/**
 * Every `--name: value` of a block.
 *
 * The value is kept as written - "175.34 77.44% 26.08%" - because that is
 * what the CSS carries and what the artifact has to show.
 */
function declarationsOf(block) {
  const out = {};
  const re = /--([a-z0-9-]+):\s*([^;]+);/g;
  let match = re.exec(block);
  while (match) {
    out[match[1]] = match[2].trim().replace(/\s+/g, ' ');
    match = re.exec(block);
  }
  return out;
}

/**
 * The token table of the product, read from the code.
 */
function readTokens() {
  const css = fs.readFileSync(TOKENS_FILE, 'utf8');
  const light = declarationsOf(blockBody(css, /:root\s*\{/));
  const dark = declarationsOf(blockBody(css, /(?:^|\n)\.dark\s*\{/));
  const theme = declarationsOf(blockBody(css, /@theme inline\s*\{/));

  // The type scale: `--text-<name>` with its two companions.
  const type = [];
  for (const [name, value] of Object.entries(theme)) {
    if (!name.startsWith('text-')) continue;
    if (name.includes('--')) continue;
    type.push({
      name,
      size: value,
      lineHeight: theme[`${name}--line-height`] || 'normal',
      letterSpacing: theme[`${name}--letter-spacing`] || 'normal',
    });
  }
  type.sort((a, b) => parseFloat(a.size) - parseFloat(b.size));

  const radius = [
    { name: 'radius-xl', value: theme['radius-xl'] },
    { name: 'radius-lg', value: theme['radius-lg'] },
    { name: 'radius-md', value: theme['radius-md'] },
    { name: 'radius-sm', value: theme['radius-sm'] },
    { name: 'radius', value: light.radius },
  ].filter((entry) => entry.value);

  return { css, light, dark, theme, type, radius };
}

module.exports = { blockBody, declarationsOf, readTokens };
