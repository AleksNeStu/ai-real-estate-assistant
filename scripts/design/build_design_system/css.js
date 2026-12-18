'use strict';

/**
 * The compiled CSS of the product.
 *
 * The candidates are the class names the artifact uses - the ones the
 * previews carry plus the ones the page itself needs - so the stylesheet is
 * exactly the stylesheet those classes need, with the real token blocks.
 */

const fs = require('fs');
const path = require('path');

const { SRC, TOKENS_FILE, req } = require('./paths');

/**
 * The product's CSS, compiled by Tailwind itself.
 */
async function compileCss(candidates) {
  const tailwind = req('tailwindcss');
  const css = fs.readFileSync(TOKENS_FILE, 'utf8');

  const stylesheetOf = (id) => {
    const file = req.resolve(`${id}/index.css`);
    return { path: file, base: path.dirname(file), content: fs.readFileSync(file, 'utf8') };
  };

  const compiler = await tailwind.compile(css, {
    base: path.join(SRC, 'app'),
    async loadStylesheet(id) {
      if (id === 'tailwindcss') return stylesheetOf('tailwindcss');
      if (id === 'leaflet/dist/leaflet.css') {
        const file = req.resolve('leaflet/dist/leaflet.css');
        return { path: file, base: path.dirname(file), content: fs.readFileSync(file, 'utf8') };
      }
      if (id === 'maplibre-gl/dist/maplibre-gl.css') {
        const file = req.resolve('maplibre-gl/dist/maplibre-gl.css');
        return { path: file, base: path.dirname(file), content: fs.readFileSync(file, 'utf8') };
      }
      return null;
    },
    async loadModule(id) {
      if (id === 'tailwindcss-animate') {
        const file = req.resolve('tailwindcss-animate');
        return { path: file, base: path.dirname(file), content: '', module: req('tailwindcss-animate') };
      }
      return null;
    },
  });

  return compiler.build([...candidates].sort());
}

module.exports = { compileCss };
