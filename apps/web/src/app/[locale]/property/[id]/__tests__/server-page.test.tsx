import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';

import * as serverApi from '@/lib/api/server';
import { buildPropertyStructuredData } from '@/lib/structured-data';
import type { Property } from '@/lib/types';

import { generateMetadata, default as PropertyPage } from '../page';

/**
 * The server side of the listing page.
 *
 * The page is read on the server now, so the metadata and the structured
 * data are decided there - and they are what a crawler and an answer engine
 * read. The view is covered by the test beside this one.
 */

jest.mock('@/lib/api/server', () => ({
  readServerProperty: jest.fn(),
  fetchServerRelated: jest.fn(),
}));

const mockNotFound = jest.fn(() => {
  throw new Error('NEXT_NOT_FOUND');
});
jest.mock('next/navigation', () => ({
  ...jest.requireActual('next/navigation'),
  notFound: () => mockNotFound(),
}));

// The metadata helper reads the message catalogue through next-intl, whose
// server build is ESM and cannot be loaded by the test runtime. The catalogue
// is not what this test is about.
jest.mock('next-intl/server', () => ({
  getTranslations: jest.fn(async () => (key: string) => key),
}));

// The view reaches the i18n routing module through the heart button, and that
// module is ESM too. The interactive parts of the page are covered by the
// test beside this one.
jest.mock('@/components/property/heart-button', () => ({
  HeartButton: () => <div data-testid="heart-button" />,
}));
jest.mock('@/components/property/MortgageEstimate', () => ({
  MortgageEstimate: () => <div data-testid="mortgage-estimate" />,
}));
jest.mock('@/components/property/NeighborhoodSummary', () => ({
  NeighborhoodSummary: () => <div data-testid="neighborhood-summary" />,
}));
jest.mock('@/components/property/property-card', () => ({
  PropertyCard: () => <div data-testid="property-card" />,
}));

const CRUMBS = [
  { name: 'Search', url: 'https://demo.propvectorai.com/en/search' },
  { name: 'Listing', url: 'https://demo.propvectorai.com/en/property/listing-1' },
];

const listing: Property = {
  id: 'listing-1',
  title: 'Bright two-room apartment',
  description: 'A sunny apartment close to the park.',
  city: 'Kraków',
  country: 'Poland',
  district: 'Stare Miasto',
  address: 'Brzozowa 12',
  latitude: 50.0614,
  longitude: 19.9374,
  property_type: 'apartment',
  listing_type: 'rent',
  rooms: 2,
  bathrooms: 1,
  area_sqm: 54,
  floor: 3,
  year_built: 2015,
  price: 2800,
  currency: 'PLN',
  has_parking: false,
  has_garden: false,
  has_pool: false,
  has_garage: false,
  has_bike_room: false,
};

describe('the metadata of a listing', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (serverApi.readServerProperty as jest.Mock).mockResolvedValue({
      status: 'found',
      property: listing,
    });
  });

  it('names the listing and where it is', async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ locale: 'en', id: 'listing-1' }),
    });

    expect(String(metadata.title)).toContain('Bright two-room apartment');
    expect(String(metadata.title)).toContain('Kraków');
    expect(String(metadata.description)).toContain('sunny apartment');
  });

  it('points the canonical at the listing itself', async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ locale: 'en', id: 'listing-1' }),
    });

    const alternates = metadata.alternates as { canonical?: string; languages?: Record<string, string> };
    expect(alternates.canonical).toBe('https://demo.propvectorai.com/en/property/listing-1');
    // The cluster points at the SAME listing in every language, not at the
    // home pages.
    expect(alternates.languages?.pl).toBe('https://demo.propvectorai.com/pl/property/listing-1');
    expect(alternates.languages?.['x-default']).toBe(
      'https://demo.propvectorai.com/en/property/listing-1',
    );
  });

  it('keeps a listing the catalogue does not hold out of the index', async () => {
    (serverApi.readServerProperty as jest.Mock).mockResolvedValue({ status: 'missing' });

    const metadata = await generateMetadata({
      params: Promise.resolve({ locale: 'en', id: 'missing' }),
    });

    expect(metadata.robots).toMatchObject({ index: false, follow: true });
  });

  it('does not take a listing out of the index because the catalogue was down', async () => {
    (serverApi.readServerProperty as jest.Mock).mockResolvedValue({ status: 'unreachable' });

    const metadata = await generateMetadata({
      params: Promise.resolve({ locale: 'en', id: 'listing-1' }),
    });

    expect(metadata.robots).toBeUndefined();
  });
});

describe('the structured data of a listing', () => {
  it('is on the page the crawler reads', async () => {
    // The builder is one half; the other half is that the page carries the
    // block. Without the server-side fetch there is no listing and no block
    // - so a deployment that cannot reach its own backend serves a listing
    // page with no structured data at all.
    jest.clearAllMocks();
    (serverApi.readServerProperty as jest.Mock).mockResolvedValue({
      status: 'found',
      property: listing,
    });
    (serverApi.fetchServerRelated as jest.Mock).mockResolvedValue([]);

    const rendered = await PropertyPage({
      params: Promise.resolve({ locale: 'en', id: 'listing-1' }),
    });

    const html = renderToStaticMarkup(rendered);
    expect(html).toContain('application/ld+json');

    const block = html.match(
      /<script type="application\/ld\+json">([\s\S]*?)<\/script>/
    );
    expect(block).not.toBeNull();

    const document = JSON.parse(block?.[1] ?? '{}') as {
      '@graph': Record<string, unknown>[];
    };
    const home = document['@graph'].find((node) => node['@type'] === 'Apartment');
    expect(home).toMatchObject({ numberOfRooms: 2 });
    const page = document['@graph'].find((node) => node['@type'] === 'RealEstateListing');
    expect(JSON.stringify(page)).toContain('2800');
    // The path on the page is the path in the graph.
    expect(html).toContain('data-testid="breadcrumbs"');
  });

  it('answers 404 for a listing the catalogue does not hold', async () => {
    (serverApi.readServerProperty as jest.Mock).mockResolvedValue({ status: 'missing' });
    (serverApi.fetchServerRelated as jest.Mock).mockResolvedValue([]);
    await expect(
      PropertyPage({ params: Promise.resolve({ locale: 'en', id: 'nope' }) })
    ).rejects.toThrow('NEXT_NOT_FOUND');
  });

  it('does not answer 404 when the catalogue cannot be reached', async () => {
    mockNotFound.mockClear();
    (serverApi.readServerProperty as jest.Mock).mockResolvedValue({ status: 'unreachable' });
    (serverApi.fetchServerRelated as jest.Mock).mockResolvedValue([]);
    await PropertyPage({ params: Promise.resolve({ locale: 'en', id: 'listing-1' }) });
    expect(mockNotFound).not.toHaveBeenCalled();
  });

  it('describes the listing, its position and its offer', () => {
    const document = buildPropertyStructuredData(listing, {
      url: 'https://demo.propvectorai.com/en/property/listing-1',
      locale: 'en',
      crumbs: CRUMBS,
    });

    const graph = document['@graph'] as Record<string, unknown>[];
    const property = graph.find((node) => node['@type'] === 'Apartment');
    expect(property).toBeDefined();

    const node = property as Record<string, unknown>;
    expect(node.name).toBe('Bright two-room apartment');
    expect(node.numberOfRooms).toBe(2);
    expect(node.geo).toMatchObject({ latitude: 50.0614, longitude: 19.9374 });
    expect(node.floorSize).toMatchObject({ value: 54 });
    const page = graph.find((entry) => entry['@type'] === 'RealEstateListing');
    expect(page).toMatchObject({
      mainEntity: { '@id': node['@id'] },
      offers: { price: 2800, priceCurrency: 'PLN', itemOffered: { '@id': node['@id'] } },
    });

    // The breadcrumb says where the listing sits.
    const breadcrumb = graph.find((node) => node['@type'] === 'BreadcrumbList');
    expect(breadcrumb).toBeDefined();
  });

  it('carries no offer for a listing without a price', () => {
    const document = buildPropertyStructuredData(
      { ...listing, price: undefined },
      { url: 'https://demo.propvectorai.com/en/property/listing-1', locale: 'en', crumbs: CRUMBS },
    );

    const graph = document['@graph'] as Record<string, unknown>[];
    const property = graph.find((node) => node['@type'] === 'RealEstateListing') as Record<string, unknown>;
    expect(property.offers).toBeUndefined();
  });
});
