/**
 * @jest-environment node
 */
import { NextRequest } from 'next/server';

import type { PlaceFigures } from '../api/places';
import type { Extensions } from '../extensions';
import type { Property } from '../types';

/** A distribution of one country: its language first, and pages it keeps out of search engines. */
const site: Extensions = {
  nav: { main: [], more: [] },
  publicRoutes: ['/welcome'],
  accountRoutes: [],
  sitemap: [],
  messages: async () => ({}),
  locales: ['pl', 'en'],
  defaultLocale: 'pl',
  pages: { '/': '/welcome' },
  unlisted: ['/property', '/tools'],
  site: {
    name: 'Acme Homes',
    publisher: {
      name: 'Acme',
      url: 'https://acme.example',
      logo: '/acme.png',
      email: 'hello@acme.example',
      address: { street: '1 Main St', postalCode: '00-001', city: 'Town', country: 'PL' },
    },
    title: () => 'Acme',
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

const seen: (string | null)[] = [];
jest.mock('next-intl/middleware', () => {
  const { NextResponse } = jest.requireActual<typeof import('next/server')>('next/server');
  return {
    __esModule: true,
    default: () => (request: NextRequest) => {
      seen.push(request.headers.get('accept-language'), request.headers.get('cookie'));
      return NextResponse.next();
    },
  };
});
jest.mock('@/lib/api/server', () => ({
  serverApiUrl: () => 'http://api.test/api/v1',
  fetchServerPlaceCatalogue: async () => ({
    places: [
      { slug: 'krakow', last_sale: '2020-01-02', districts: [{ name: 'Old', slug: 'old' }] },
    ],
  }),
}));

const ORIGIN = 'https://demo.propvectorai.com';

async function open(path: string, headers: Record<string, string> = {}) {
  const { proxy } = await import('@/proxy');
  return proxy(new NextRequest(new URL(`https://acme.example${path}`), { headers }));
}

describe('the language of a site of one country', () => {
  it('is not guessed from the browser, and a choice of the visitor is kept', async () => {
    seen.length = 0;
    await open('/', { 'accept-language': 'de', cookie: 'NEXT_LOCALE=en' });
    expect(seen).toEqual([null, 'NEXT_LOCALE=en']);
  });

  it('is the one an unknown reader is sent to', async () => {
    const { routing } = await import('@/i18n/routing');
    const { languageAlternates } = await import('../metadata');
    expect(routing.defaultLocale).toBe('pl');
    expect(languageAlternates('/pricing')['x-default']).toBe(`${ORIGIN}/pl/pricing`);
  });
});

describe('a page the site keeps out of search engines', () => {
  it.each(['/pl/tools', '/en/property/42'])('says so at %s and still opens', async (path) => {
    const response = await open(path);
    expect(response.status).toBe(200);
    expect(response.headers.get('x-robots-tag')).toBe('noindex, follow');
  });

  it('is an exception', async () => {
    expect((await open('/pl/valuation/krakow')).headers.get('x-robots-tag')).toBeNull();
  });

  it('is in no list for a crawler', async () => {
    global.fetch = jest.fn(async () => ({
      ok: true,
      json: async () => ({ properties: [{ id: 'one', title: 'One' }] }),
    })) as unknown as typeof fetch;
    const { default: sitemap } = await import('@/app/sitemap');
    const { GET } = await import('@/app/llms.txt/route');
    const urls = (await sitemap()).map(({ url }) => url).join('\n');
    const text = await (await GET()).text();

    expect(urls).not.toMatch(/\/property|\/tools/);
    expect(text).not.toMatch(/\/property|\/tools|catalogue of this deployment/);
    expect(text).toContain(`${ORIGIN}/pl/valuation`);
    expect(text).not.toContain('/en/');
  });
});

it('names every language of a page in the sitemap of a site of its own, its own first', async () => {
  global.fetch = jest.fn(async () => ({ ok: false })) as unknown as typeof fetch;
  const { default: sitemap } = await import('@/app/sitemap');
  const urls = (await sitemap()).map(({ url }) => url);

  expect(urls.filter((url) => url.endsWith('/valuation/krakow'))).toEqual([
    `${ORIGIN}/pl/valuation/krakow`,
    `${ORIGIN}/en/valuation/krakow`,
  ]);
});

it('says who publishes the site, at an address that is no redirect', async () => {
  const { buildStructuredData } = await import('../structured-data');
  const [organization, website] = buildStructuredData('en')['@graph'] as Record<string, unknown>[];

  expect(organization).toMatchObject({
    logo: `${ORIGIN}/acme.png`,
    email: 'hello@acme.example',
    address: { '@type': 'PostalAddress', addressLocality: 'Town', addressCountry: 'PL' },
  });
  expect(website.url).toBe(`${ORIGIN}/pl`);
});

it('does not offer a flat that was sold', async () => {
  const { buildPropertyStructuredData } = await import('../structured-data');
  const flat = {
    title: 'Flat',
    city: 'Kraków',
    property_type: 'apartment',
    listing_type: 'sale',
    price: 500000,
    scraped_at: '2026-12-26T00:00:00',
  } as Property;
  const options = { url: `${ORIGIN}/pl/property/1`, locale: 'pl', crumbs: [] };
  const text = (property: Property) =>
    JSON.stringify(buildPropertyStructuredData(property, options));

  expect(text({ ...flat, source_platform: 'rcn' })).not.toMatch(
    /Offer|InStock|datePosted|RealEstateListing/
  );
  expect(text(flat)).toMatch(/InStock/);
});

describe('place pages another site publishes too', () => {
  const figures = { slug: 'krakow', district_slug: '' } as PlaceFigures;

  beforeEach(() => {
    process.env.PLACE_PAGES_ORIGIN = 'https://main.example/';
    process.env.PLACE_PAGES_LOCALES = 'pl';
  });
  afterEach(() => {
    delete process.env.PLACE_PAGES_ORIGIN;
    delete process.env.PLACE_PAGES_LOCALES;
  });

  it('name that site as the original, in the languages it has', async () => {
    const { placeAlternates } = await import('../place-pages');
    expect(placeAlternates('pl', `/valuation/${figures.slug}`)).toEqual({
      canonical: 'https://main.example/pl/valuation/krakow',
    });
    const english = placeAlternates('en', `/valuation/${figures.slug}`);
    expect(english.canonical).toBe(`${ORIGIN}/en/valuation/krakow`);
    // A page that is a copy is no translation of this one.
    expect(Object.keys(english.languages ?? {})).toEqual(['en']);
  });

  it('are not in the sitemap', async () => {
    global.fetch = jest.fn(async () => ({ ok: false })) as unknown as typeof fetch;
    const { default: sitemap } = await import('@/app/sitemap');
    const urls = (await sitemap()).map(({ url }) => url);
    expect(urls.some((url) => url.includes('/valuation/krakow'))).toBe(false);
    expect(urls).toContain(`${ORIGIN}/pl/valuation`);
  });

  it('are their own original without the setting', async () => {
    delete process.env.PLACE_PAGES_ORIGIN;
    const { placeAlternates } = await import('../place-pages');
    expect(placeAlternates('pl', '/valuation/krakow').canonical).toBe(
      `${ORIGIN}/pl/valuation/krakow`
    );
  });
});
