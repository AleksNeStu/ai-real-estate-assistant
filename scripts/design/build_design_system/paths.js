'use strict';

/**
 * The paths and the module resolver of the design-system build.
 *
 * The dependencies live in `apps/web/node_modules`, not in the root one, so
 * the resolver is created against the web package.
 */

const path = require('path');
const { createRequire } = require('module');

const ROOT = path.join(__dirname, '..', '..', '..');
const WEB = path.join(ROOT, 'apps', 'web');
const SRC = path.join(WEB, 'src');
const UI_DIR = path.join(SRC, 'components', 'ui');
const TOKENS_FILE = path.join(SRC, 'app', 'globals.css');
const OUT_DIR = path.join(ROOT, 'docs', 'design-system');
const OUT_HTML = path.join(OUT_DIR, 'index.html');
const OUT_README = path.join(OUT_DIR, 'README.md');

// The dependencies live in `apps/web/node_modules`, not in the root one.
const req = createRequire(path.join(WEB, 'package.json'));

module.exports = {
  ROOT,
  WEB,
  SRC,
  UI_DIR,
  TOKENS_FILE,
  OUT_DIR,
  OUT_HTML,
  OUT_README,
  req,
};
