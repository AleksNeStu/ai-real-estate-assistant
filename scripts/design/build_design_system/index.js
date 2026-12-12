'use strict';

/**
 * The public surface of the design-system build.
 *
 * The parts live next to this file; the entry script
 * (`scripts/design/build_design_system.js`) requires them by explicit path.
 */

const { blockBody, declarationsOf, readTokens } = require('./tokens');
const { contrast, hslToHex } = require('./color');
const { build } = require('./build');

module.exports = { readTokens, blockBody, declarationsOf, hslToHex, contrast, build };
