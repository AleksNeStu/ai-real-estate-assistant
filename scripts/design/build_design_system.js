#!/usr/bin/env node
'use strict';

/**
 * Build the Design System artifact of this repository.
 *
 * The artifact is a single static page - `docs/design-system/index.html` - that
 * shows the design system as the CODE implements it, not as a document
 * describes it:
 *
 *   - the palette in BOTH themes, resolved from the real token values;
 *   - the type scale, micro to display, with the real sizes and tracking;
 *   - the three measures and the radius scale;
 *   - a live preview of every primitive in `apps/web/src/components/ui`,
 *     server-rendered from the real component source, so every class string
 *     in the preview is the class string the product uses.
 *
 * The page carries the compiled CSS of the product's own `globals.css`, so a
 * token that changes in the code changes in the artifact on the next build.
 *
 * Zero arguments (Rule 249). Run it from anywhere:
 *
 *     node scripts/design/build_design_system.js
 *
 * The build itself lives in `scripts/design/build_design_system/`; this file
 * is the entry point and the stable surface of the script.
 *
 * `scripts/design/check_design_system.js` reads the built page back and
 * reports the drift between the tokens in the code and the tokens in the page.
 */

const { readTokens, blockBody, declarationsOf, hslToHex, contrast, build } = require('./build_design_system/index');

module.exports = { readTokens, blockBody, declarationsOf, hslToHex, contrast };

if (require.main === module) {
  build().catch((error) => {
    console.error(error);
    process.exit(1);
  });
}
