/**
 * @jest-environment node
 */
import { NextRequest } from 'next/server';

import type { Extensions } from '../extensions';

/** A distribution that is a site of its own, in every place that has to know. */
const site: Extensions = {
  nav: { main: [], more: [] },
  publicRoutes: ['/welcome', '/our-terms'],
  accountRoutes: [],
  sitemap: [],
  messages: async () => ({}),
  locales: ['pl', 'en'],
  pages: { '/': '/welcome', '/terms': '/our-terms' },
  without: ['/search', '/showcase'],
  wording: async (locale) => ({
    footer: { studioNote: `Ours (${locale})`, notAKey: 'ignored' },
    workspace: { matches: { over: 'lost its placeholders' } },
  }),
  site: {
    name: 'Acme Homes',
    publisher: { name: 'Acme', url: 'https://acme.example' },
    title: (locale) => `Acme (${locale})`,
    description: () => 'Homes',
    keywords: ['homes'],
    llms: '# Acme Homes',
  },
};

jest.mock('@/extensions', () => ({
  get extensions() {
    return site;
  },
}));
jest.mock('next-intl/server', () => ({ getTranslations: jest.fn() }));
jest.mock('next-intl/routing', () => ({ defineRouting: (config: unknown) => config }));
jest.mock('next-intl/middleware', () => {
  const { NextResponse } = jest.requireActual<typeof import('next/server')>('next/server');
  return {
    __esModule: true,
    default: () => () =>
      NextResponse.next({ request: { headers: new Headers({ 'x-next-intl-locale': 'pl' }) } }),
  };
});

async function open(path: string) {
  const { proxy } = await import('@/proxy');
  const response = await proxy(new NextRequest(new URL(`https://acme.example${path}`)));
  const page = response.headers.get('x-middleware-rewrite');
  return { response, page: page && new URL(page).pathname + new URL(page).search };
}

it.each([
  ['/pl', '/pl/welcome'],
  ['/pl/terms/', '/pl/our-terms'],
  ['/en/terms?from=mail', '/en/our-terms?from=mail'],
])('shows its own page at %s', async (address, page) => {
  const answer = await open(address);

  expect(answer.page).toBe(page);
  expect(answer.response.headers.get('location')).toBeNull();
  // Without these the page would not know its language, and Next would not read the rewrite.
  expect(answer.response.headers.get('x-middleware-request-x-next-intl-locale')).toBe('pl');
  expect(answer.response.headers.get('x-middleware-next')).toBeNull();
});

it.each(['/pl/search', '/pl/search/', '/en/showcase/tour'])(
  'has no page at %s',
  async (address) => {
    expect((await open(address)).page).toMatch(/\/not-here$/);
  }
);

it.each(['/pl/anything', '/de/valuation'])('does not ask for a sign-in at %s', async (address) => {
  const { response, page } = await open(address);

  expect(page).toMatch(/\/not-here$/);
  expect(response.headers.get('location')).toBeNull();
});

it('describes the pages of the application to an answer engine, and not its own', async () => {
  const { GET } = await import('@/app/llms.txt/route');
  const text = await (await GET()).text();

  expect(text).toMatch(/^# Acme Homes/);
  expect(text).toContain('/en/valuation');
  expect(text).not.toMatch(/\/en\/search|\[The landing page\]|Demo/);
});

it('leaves every other page to the application', async () => {
  expect((await open('/pl/valuation/krakow')).page).toBeNull();
  expect((await open('/pl/tools')).page).toBeNull();
});

it('links to no page it does not have', async () => {
  const { MAIN_LINKS, MORE_LINKS } = await import('../nav');
  const links = [...MAIN_LINKS, ...MORE_LINKS].map(({ href }) => href);

  expect(links).not.toContain('/search');
  expect(links).not.toContain('/showcase');
  expect(links).toContain('/valuation');
});

it('speaks the languages it names', async () => {
  const { isValidLocale, locales } = await import('@/i18n/config');
  const { languageAlternates } = await import('../metadata');

  expect(locales).toEqual(['pl', 'en']);
  expect(isValidLocale('de')).toBe(false);
  expect(Object.keys(languageAlternates('/terms'))).toEqual(['pl', 'en', 'x-default']);
});

it('says a text of the application in its own words, and breaks none', async () => {
  const { catalogueFor } = await import('@/i18n/catalogue');
  const polish = (await catalogueFor('pl')) as {
    footer: Record<string, string>;
    workspace: { matches: Record<string, string> };
  };

  expect(polish.footer.studioNote).toBe('Ours (pl)');
  expect(polish.footer.notAKey).toBeUndefined();
  expect(polish.workspace.matches.over).toContain('{fact}');
});

it('is not the demo for a search engine', async () => {
  const { buildStructuredData } = await import('../structured-data');
  const { SITE_NAME } = await import('../distribution');
  const text = JSON.stringify(buildStructuredData('pl'));

  expect(SITE_NAME).toBe('Acme Homes');
  expect(text).toContain('Acme Homes');
  expect(text).not.toMatch(/Demo|github|MIT/);
});
