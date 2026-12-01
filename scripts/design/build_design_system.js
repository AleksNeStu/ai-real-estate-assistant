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
 * `scripts/design/check_design_system.js` reads the built page back and
 * reports the drift between the tokens in the code and the tokens in the page.
 */

const fs = require('fs');
const path = require('path');
const Module = require('module');
const { createRequire } = require('module');

const ROOT = path.join(__dirname, '..', '..');
const WEB = path.join(ROOT, 'apps', 'web');
const SRC = path.join(WEB, 'src');
const UI_DIR = path.join(SRC, 'components', 'ui');
const TOKENS_FILE = path.join(SRC, 'app', 'globals.css');
const OUT_DIR = path.join(ROOT, 'docs', 'design-system');
const OUT_HTML = path.join(OUT_DIR, 'index.html');
const OUT_README = path.join(OUT_DIR, 'README.md');

// The dependencies live in `apps/web/node_modules`, not in the root one.
const req = createRequire(path.join(WEB, 'package.json'));

/* ------------------------------------------------------------------ *
 * The token file
 * ------------------------------------------------------------------ */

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
 *
 * `light` and `dark` are the two theme blocks of `globals.css`; `theme` is the
 * `@theme inline` block, where the type scale, the radius scale and the
 * measures are declared.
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

/* ------------------------------------------------------------------ *
 * Colour helpers
 * ------------------------------------------------------------------ */

/** An HSL triple as the token file writes it -> {h, s, l}. */
function parseHsl(value) {
  const parts = String(value).split(/\s+/);
  if (parts.length !== 3) return null;
  const h = Number.parseFloat(parts[0]);
  const s = Number.parseFloat(parts[1]);
  const l = Number.parseFloat(parts[2]);
  if ([h, s, l].some((n) => Number.isNaN(n))) return null;
  return { h, s: s / 100, l: l / 100 };
}

/** An HSL triple -> `#rrggbb`, the way a browser renders it. */
function hslToHex(value) {
  const hsl = parseHsl(value);
  if (!hsl) return null;
  const { h, s, l } = hsl;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const hp = (((h % 360) + 360) % 360) / 60;
  const x = c * (1 - Math.abs((hp % 2) - 1));
  let rgb;
  if (hp < 1) rgb = [c, x, 0];
  else if (hp < 2) rgb = [x, c, 0];
  else if (hp < 3) rgb = [0, c, x];
  else if (hp < 4) rgb = [0, x, c];
  else if (hp < 5) rgb = [x, 0, c];
  else rgb = [c, 0, x];
  const m = l - c / 2;
  const to = (n) =>
    Math.round((n + m) * 255)
      .toString(16)
      .padStart(2, '0');
  return `#${to(rgb[0])}${to(rgb[1])}${to(rgb[2])}`;
}

/** The relative luminance of a colour, per WCAG 2.x. */
function luminance(value) {
  const hsl = parseHsl(value);
  if (!hsl) return null;
  const { h, s, l } = hsl;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const hp = (((h % 360) + 360) % 360) / 60;
  const x = c * (1 - Math.abs((hp % 2) - 1));
  let rgb;
  if (hp < 1) rgb = [c, x, 0];
  else if (hp < 2) rgb = [x, c, 0];
  else if (hp < 3) rgb = [0, c, x];
  else if (hp < 4) rgb = [0, x, c];
  else if (hp < 5) rgb = [x, 0, c];
  else rgb = [c, 0, x];
  const m = l - c / 2;
  return rgb
    .map((n) => n + m)
    .map((n) => (n <= 0.03928 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4))
    .reduce((acc, n, i) => acc + n * [0.2126, 0.7152, 0.0722][i], 0);
}

/** The contrast ratio between two colours, per WCAG 2.x. */
function contrast(a, b) {
  const la = luminance(a);
  const lb = luminance(b);
  if (la === null || lb === null) return null;
  const [hi, lo] = la > lb ? [la, lb] : [lb, la];
  return (hi + 0.05) / (lo + 0.05);
}

/* ------------------------------------------------------------------ *
 * Server-side rendering of the real components
 * ------------------------------------------------------------------ */

/**
 * The modules the components pull in that need a browser - or a Next.js
 * runtime - and that the artifact has to stand in for.
 *
 * The portal shim is the important one: Radix renders a menu or a select
 * panel into `document.body`, which in a static page would leave the panel
 * out of the markup. The shim renders it where it is written instead.
 */
const MOCKS = {
  'next-intl': {
    useLocale: () => 'en',
    useTranslations: () => (key) =>
      key === 'changeLanguage' ? 'Change language' : key,
  },
  '@/i18n/navigation': {
    usePathname: () => '/en',
    useRouter: () => ({ replace: () => {}, push: () => {} }),
    createNavigation: () => ({ usePathname: () => '/en', useRouter: () => ({}) }),
  },
  'react-leaflet': {
    useMap: () => ({ getPane: () => null, getContainer: () => null }),
  },
  '@radix-ui/react-portal': {
    Portal: ({ children }) => children,
  },
};

const originalLoad = Module._load;
Module._load = function load(request, parent, isMain) {
  if (Object.prototype.hasOwnProperty.call(MOCKS, request)) {
    return MOCKS[request];
  }
  return originalLoad.call(this, request, parent, isMain);
};

const originalResolve = Module._resolveFilename;
Module._resolveFilename = function resolveFilename(request, parent, isMain, options) {
  let target = request;
  if (target.startsWith('@/')) target = path.join(SRC, target.slice(2));
  try {
    return originalResolve.call(this, target, parent, isMain, options);
  } catch (error) {
    // The `@/` alias resolves to a file without an extension; TypeScript
    // sources carry one.
    for (const ext of ['.tsx', '.ts']) {
      if (fs.existsSync(target + ext)) return target + ext;
    }
    throw error;
  }
};

const ts = req('typescript');

/** Compile a TypeScript source to CommonJS and run it. */
function compileTs(module_, filename) {
  const source = fs.readFileSync(filename, 'utf8');
  const { outputText } = ts.transpileModule(source, {
    fileName: filename,
    compilerOptions: {
      jsx: ts.JsxEmit.ReactJSX,
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
    },
  });
  module_._compile(outputText, filename);
}

require.extensions['.tsx'] = compileTs;
require.extensions['.ts'] = compileTs;

/* ------------------------------------------------------------------ *
 * The primitives
 * ------------------------------------------------------------------ */

/**
 * A preview per primitive file.
 *
 * `render` returns the React tree; the preview is server-rendered from the
 * real component, so the markup in the artifact is the markup the product
 * produces.
 */
function primitivePreviews() {
  const React = req('react');
  const h = React.createElement;

  const badge = require(path.join(UI_DIR, 'badge.tsx'));
  const button = require(path.join(UI_DIR, 'button.tsx'));
  const card = require(path.join(UI_DIR, 'card.tsx'));
  const chartFrame = require(path.join(UI_DIR, 'chart-frame.tsx'));
  const dropdown = require(path.join(UI_DIR, 'dropdown-menu.tsx'));
  const input = require(path.join(UI_DIR, 'input.tsx'));
  const label = require(path.join(UI_DIR, 'label.tsx'));
  const languageSwitcher = require(path.join(UI_DIR, 'language-switcher.tsx'));
  const ledger = require(path.join(UI_DIR, 'ledger.tsx'));
  const mapTileTheme = require(path.join(UI_DIR, 'map-tile-theme.tsx'));
  const modal = require(path.join(UI_DIR, 'modal.tsx'));
  const monoAnnotation = require(path.join(UI_DIR, 'mono-annotation.tsx'));
  const pageHeader = require(path.join(UI_DIR, 'page-header.tsx'));
  const progress = require(path.join(UI_DIR, 'progress.tsx'));
  const select = require(path.join(UI_DIR, 'select.tsx'));
  const separator = require(path.join(UI_DIR, 'separator.tsx'));
  const skeleton = require(path.join(UI_DIR, 'skeleton.tsx'));
  const sonner = require(path.join(UI_DIR, 'sonner.tsx'));
  const states = require(path.join(UI_DIR, 'states.tsx'));
  const statTile = require(path.join(UI_DIR, 'stat-tile.tsx'));
  const sw = require(path.join(UI_DIR, 'switch.tsx'));
  const tabs = require(path.join(UI_DIR, 'tabs.tsx'));
  const toolCard = require(path.join(UI_DIR, 'tool-card.tsx'));

  const previews = [];

  previews.push({
    id: 'badge',
    title: 'Badge',
    render: () =>
      h(
        'div',
        { className: 'flex flex-wrap items-center gap-2' },
        h(badge.Badge, { variant: 'default' }, 'Default'),
        h(badge.Badge, { variant: 'secondary' }, 'Secondary'),
        h(badge.Badge, { variant: 'destructive' }, 'Destructive'),
        h(badge.Badge, { variant: 'outline' }, 'Outline')
      ),
  });

  const buttonVariants = ['default', 'ink', 'outline', 'secondary', 'ghost', 'link', 'destructive'];
  previews.push({
    id: 'button',
    title: 'Button',
    note: 'Seven variants, four sizes. The teal one is the single primary action of a screen.',
    render: () =>
      h(
        'div',
        { className: 'flex flex-col gap-4' },
        h(
          'div',
          { className: 'flex flex-wrap items-center gap-2' },
          buttonVariants.map((variant) =>
            h(button.Button, { key: variant, variant }, variant)
          )
        ),
        h(
          'div',
          { className: 'flex flex-wrap items-center gap-2' },
          h(button.Button, { size: 'sm' }, 'Small'),
          h(button.Button, { size: 'default' }, 'Default'),
          h(button.Button, { size: 'lg' }, 'Large'),
          h(button.Button, { size: 'icon', 'aria-label': 'Icon' }, '•')
        )
      ),
  });

  previews.push({
    id: 'card',
    title: 'Card',
    note: 'A card is an object: a listing, a tool result, a dialog. A list is a ledger.',
    render: () =>
      h(
        card.Card,
        { className: 'max-w-sm' },
        h(
          card.CardHeader,
          null,
          h(card.CardTitle, null, 'Kraków · Ślus街'),
          h(card.CardDescription, null, 'Two rooms, 64 m², third floor')
        ),
        h(card.CardContent, null, h('p', { className: 'text-app text-muted-foreground' }, 'The body of the card.')),
        h(card.CardFooter, null, h(button.Button, { size: 'sm' }, 'Open'))
      ),
  });

  previews.push({
    id: 'chart-frame',
    title: 'ChartFrame',
    note: 'The chart area reserves its height, so a late chart never pushes the page down.',
    render: () =>
      h(
        chartFrame.ChartFrame,
        { title: 'Prices by quarter', caption: 'notarial register · 2025–2026', height: 140 },
        h(
          'div',
          { className: 'flex h-full items-end gap-2 pt-2' },
          ['chart-1', 'chart-2', 'chart-3', 'chart-4', 'chart-5'].map((token, index) =>
            h('div', {
              key: token,
              className: `w-8 rounded-sm bg-${token}`,
              style: { height: `${40 + index * 20}px` },
            })
          )
        )
      ),
  });

  previews.push({
    id: 'dropdown-menu',
    title: 'DropdownMenu',
    render: () =>
      h(
        dropdown.DropdownMenu,
        { open: true },
        h(dropdown.DropdownMenuTrigger, null, h(button.Button, null, 'Open')),
        h(
          dropdown.DropdownMenuContent,
          null,
          h(dropdown.DropdownMenuItem, null, 'Search'),
          h(dropdown.DropdownMenuItem, null, 'Compare'),
          h(dropdown.DropdownMenuSeparator, null),
          h(dropdown.DropdownMenuLabel, null, 'Recent'),
          h(dropdown.DropdownMenuItem, null, 'Kraków')
        )
      ),
  });

  previews.push({
    id: 'input',
    title: 'Input',
    render: () =>
      h(
        'div',
        { className: 'flex max-w-sm flex-col gap-2' },
        h(label.Label, { htmlFor: 'city' }, 'City'),
        h(input.Input, { id: 'city', placeholder: 'Kraków', defaultValue: 'Kraków' }),
        h(input.Input, { id: 'city-disabled', placeholder: 'Disabled', disabled: true })
      ),
  });

  previews.push({
    id: 'label',
    title: 'Label',
    render: () => h(label.Label, null, 'A label states what a thing is'),
  });

  previews.push({
    id: 'language-switcher',
    title: 'LanguageSwitcher',
    render: () => h(languageSwitcher.LanguageSwitcher, null),
  });

  previews.push({
    id: 'ledger',
    title: 'Ledger',
    note: 'Lists are ledgers: rows separated by hairlines, opened by an ink rule.',
    render: () =>
      h(
        ledger.Ledger,
        null,
        h(
          ledger.LedgerRow,
          null,
          h(ledger.MonoAnnotation, null, '17'),
          h('span', { className: 'text-body text-foreground' }, 'LLM providers'),
          h(ledger.MutedText, null, 'no key required')
        ),
        h(
          ledger.LedgerRow,
          null,
          h(ledger.MonoAnnotation, null, '9'),
          h('span', { className: 'text-body text-foreground' }, 'languages maintained'),
          h(ledger.MutedText, null, 'English, Polish, Russian')
        )
      ),
  });

  previews.push({
    id: 'map-tile-theme',
    title: 'MapTileTheme',
    note: 'Renders nothing: it is a child of Leaflet’s map, and it sets the tile pane’s filter.',
    render: () =>
      h(
        'div',
        { className: 'flex flex-col gap-1 font-mono text-annot text-muted-foreground' },
        h('span', null, `light: ${mapTileTheme.LIGHT_TILE_FILTER}`),
        h('span', null, `dark:  ${mapTileTheme.DARK_TILE_FILTER}`)
      ),
  });

  previews.push({
    id: 'modal',
    title: 'Modal',
    note: 'The native <dialog> element: top layer, focus trap, Escape.',
    render: () =>
      h(
        'div',
        { className: 'ds-modal' },
        h(
          modal.Modal,
          { open: true, onClose: () => {}, title: 'Delete this search?', description: 'The saved search is removed.' },
          h('p', { className: 'text-app text-muted-foreground' }, 'The body of the dialog.'),
          h(
            'div',
            { className: 'mt-4 flex justify-end gap-2' },
            h(button.Button, { size: 'sm', variant: 'outline' }, 'Cancel'),
            h(button.Button, { size: 'sm', variant: 'destructive' }, 'Delete')
          )
        )
      ),
  });

  previews.push({
    id: 'mono-annotation',
    title: 'MonoAnnotation',
    note: 'Small mono text is allowed only when it is data: a route, a source, a count, a status.',
    render: () =>
      h(
        'div',
        { className: 'flex flex-wrap items-center gap-3' },
        h(monoAnnotation.MonoAnnotation, null, '0.21s'),
        h(monoAnnotation.MonoAnnotation, { tone: 'success' }, 'ok'),
        h(monoAnnotation.MonoAnnotation, { tone: 'warning' }, 'degraded'),
        h(monoAnnotation.MonoAnnotation, { tone: 'destructive' }, 'failed')
      ),
  });

  previews.push({
    id: 'page-header',
    title: 'PageHeader / SectionHeader',
    note: 'The one title block of the product: every route renders its heading through it.',
    render: () =>
      h(
        'div',
        { className: 'flex flex-col gap-6' },
        h(
          pageHeader.PageHeader,
          {
            title: 'Property search',
            description: 'Ask in your own words; get matched listings with their evidence.',
            actions: h(button.Button, null, 'New search'),
          },
          h(monoAnnotation.MonoAnnotation, null, '12 routes')
        ),
        h(
          pageHeader.SectionHeader,
          { title: 'Matched listings', description: 'The three that fit the brief best.' }
        )
      ),
  });

  previews.push({
    id: 'progress',
    title: 'Progress',
    render: () => h(progress.Progress, { value: 62 }),
  });

  previews.push({
    id: 'select',
    title: 'Select',
    render: () =>
      h(
        select.Select,
        { open: true, defaultValue: 'krakow' },
        h(
          select.SelectTrigger,
          { className: 'max-w-xs' },
          h(select.SelectValue, { placeholder: 'Choose a city' })
        ),
        h(
          select.SelectContent,
          null,
          h(select.SelectItem, { value: 'krakow' }, 'Kraków'),
          h(select.SelectItem, { value: 'warsaw' }, 'Warsaw'),
          h(select.SelectItem, { value: 'gdansk' }, 'Gdańsk')
        )
      ),
  });

  previews.push({
    id: 'separator',
    title: 'Separator',
    render: () =>
      h(
        'div',
        { className: 'flex max-w-sm flex-col gap-3' },
        h(separator.Separator, null),
        h(separator.Separator, { orientation: 'vertical', className: 'h-8' })
      ),
  });

  previews.push({
    id: 'skeleton',
    title: 'Skeleton',
    render: () =>
      h(
        'div',
        { className: 'flex flex-col gap-2' },
        h(skeleton.Skeleton, { className: 'h-4 w-40' }),
        h(skeleton.Skeleton, { className: 'h-4 w-64' })
      ),
  });

  previews.push({
    id: 'sonner',
    title: 'Toaster',
    note: 'The notification host. Toasts are raised by the app, not by the component.',
    render: () => h(sonner.Toaster, null),
  });

  previews.push({
    id: 'states',
    title: 'EmptyState / ErrorState / LoadingState',
    note: 'The three states every data surface can be in.',
    render: () =>
      h(
        'div',
        { className: 'flex flex-col gap-6' },
        h(states.EmptyState, {
          title: 'No listings match yet',
          description: 'Try another city, or widen the budget.',
          action: h(button.Button, { size: 'sm', variant: 'outline' }, 'Reset filters'),
        }),
        h(states.ErrorState, {
          title: 'The register did not answer',
          description: 'The notarial register timed out. The cached prices are still shown.',
          onRetry: () => {},
          retryLabel: 'Retry',
        }),
        h(states.LoadingState, { rows: 3 })
      ),
  });

  previews.push({
    id: 'stat-tile',
    title: 'StatTile',
    note: 'One number, one thing the number is about.',
    render: () =>
      h(
        'div',
        { className: 'flex gap-8' },
        h(statTile.StatTile, { value: '$29', label: 'Pro, per month' }),
        h(statTile.StatTile, { value: '826 919', label: 'notarial deeds', hint: 'Poland · 2026' })
      ),
  });

  previews.push({
    id: 'switch',
    title: 'Switch',
    render: () =>
      h(
        'div',
        { className: 'flex items-center gap-4' },
        h(sw.Switch, { checked: true, 'aria-label': 'On' }),
        h(sw.Switch, { checked: false, 'aria-label': 'Off' })
      ),
  });

  previews.push({
    id: 'tabs',
    title: 'Tabs',
    render: () =>
      h(
        tabs.Tabs,
        { defaultValue: 'list' },
        h(
          tabs.TabsList,
          null,
          h(tabs.TabsTrigger, { value: 'list' }, 'List'),
          h(tabs.TabsTrigger, { value: 'map' }, 'Map'),
          h(tabs.TabsTrigger, { value: 'table' }, 'Table')
        ),
        h(tabs.TabsContent, { value: 'list' }, 'The list of matched listings.')
      ),
  });

  previews.push({
    id: 'tool-card',
    title: 'ToolCard',
    note: 'What the agent called, what it asked for, what came back.',
    render: () =>
      h(
        toolCard.ToolCard,
        {
          name: 'search_properties',
          label: 'Search',
          duration: '0.21s',
          args: '{ "city": "Kraków", "rooms": 2 }',
          verdict: '12 listings match the brief.',
          steps: ['resolved the district', 'read the register', 'ranked 12 listings'],
          sources: [{ title: 'notarial register', kind: 'catalogue', confidence: 'high' }],
          status: 'ok',
        },
        h('p', { className: 'text-app text-muted-foreground' }, 'The result of the call.')
      ),
  });

  return previews;
}

/* ------------------------------------------------------------------ *
 * The compiled CSS
 * ------------------------------------------------------------------ */

/**
 * The product's CSS, compiled by Tailwind itself.
 *
 * The candidates are the class names the artifact uses - the ones the
 * previews carry plus the ones the page itself needs - so the stylesheet is
 * exactly the stylesheet those classes need, with the real token blocks.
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

/* ------------------------------------------------------------------ *
 * The page
 * ------------------------------------------------------------------ */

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

/* ------------------------------------------------------------------ *
 * Build
 * ------------------------------------------------------------------ */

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

/* ------------------------------------------------------------------ *
 * The README
 * ------------------------------------------------------------------ */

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

module.exports = { readTokens, blockBody, declarationsOf, hslToHex, contrast };

if (require.main === module) {
  build().catch((error) => {
    console.error(error);
    process.exit(1);
  });
}
