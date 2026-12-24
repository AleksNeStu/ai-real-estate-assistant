'use strict';

/**
 * Server-side rendering of the real components.
 *
 * The components are the product's own sources, compiled and rendered here, so
 * every class string in the artifact is the class string the product uses.
 */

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

const fs = require('fs');
const path = require('path');
const Module = require('module');

const { SRC, UI_DIR, req } = require('./paths');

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
  const pageShell = require(path.join(UI_DIR, 'page-shell.tsx'));
  const progress = require(path.join(UI_DIR, 'progress.tsx'));
  const select = require(path.join(UI_DIR, 'select.tsx'));
  const breadcrumbs = require(path.join(UI_DIR, 'breadcrumbs.tsx'));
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
    id: 'breadcrumbs',
    title: 'Breadcrumbs',
    note: 'The path of a nested page; the same list feeds its BreadcrumbList.',
    render: () =>
      h(breadcrumbs.Breadcrumbs, {
        label: 'Breadcrumb',
        crumbs: [
          { name: 'Valuation', url: 'https://example.com/en/valuation' },
          { name: 'Krakow', url: 'https://example.com/en/valuation/krakow' },
        ],
      }),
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
    id: 'page-shell',
    title: 'PageShell / PageBand',
    note: 'The column of every page: one measure, the top bar\'s gutter, the title at the same height on every route. A panel page is a band, then panes with their own rules.',
    render: () =>
      h(
        pageShell.PageShell,
        { measure: 'page', className: 'min-h-0 rounded-lg border border-border' },
        h(
          pageShell.PageBand,
          null,
          h(pageHeader.PageHeader, {
            title: 'Market trends',
            description: 'Prices by district, with their register and period.',
          })
        ),
        h('div', { className: pageShell.PAGE_PANE }, h(monoAnnotation.MonoAnnotation, null, 'px-6 py-6'))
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
        h(statTile.StatTile, { value: '€22', label: 'hosted, per month', hint: 'planned' }),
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

module.exports = { primitivePreviews };
