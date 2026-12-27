import { render, screen, within } from '@testing-library/react';

import * as serverApi from '@/lib/api/server';
import type { PlaceFigures, PlaceSummary } from '@/lib/api/places';

import { PlaceDirectory } from '@/components/valuation/place-links';
import PlacePage, { placeCrumbs, PlaceRoute } from '@/components/valuation/place-page';
import { generateMetadata } from '../page';

/**
 * The pages of a place.
 *
 * A city or a district has no flat to price, so the page is not an estimate:
 * it is what the official register holds for that place - the price a square
 * metre costs there, how many registered sales the figure is measured on, the
 * period those sales cover and the sales themselves.
 *
 * The response below is a recorded reading of the register, and the test says
 * what a reader has to find on the page: the figures, their sample and their
 * period. A page that shows a number without saying where it came from is
 * not an answer.
 */
jest.mock('@/lib/api/server', () => ({
  fetchServerValuation: jest.fn(),
  fetchServerPlaceFigures: jest.fn(),
  fetchServerPlaceCatalogue: jest.fn(),
}));

jest.mock('next/navigation', () => ({
  permanentRedirect: (to: string) => {
    throw new Error(`permanentRedirect:${to}`);
  },
}));

// The metadata helper and the page read the catalogue through next-intl,
// whose server build is ESM and cannot be loaded by the test runtime. The
// catalogue itself is the real one, so the copy the test reads is the copy a
// reader reads.
jest.mock('next-intl/server', () => {
  const { formatMessage } = jest.requireActual('../../../../../../__mocks__/next-intl');
  const catalog = jest.requireActual('../../../../../../messages/en.json');

  const resolve = (namespace: string | undefined, key: string): unknown => {
    let scope: unknown = catalog;
    for (const part of [...(namespace ?? '').split('.'), ...key.split('.')]) {
      if (!part) continue;
      scope = (scope as Record<string, unknown> | undefined)?.[part];
    }
    return scope;
  };

  return {
    getTranslations: jest.fn(
      async ({ namespace }: { namespace?: string } = {}) =>
        (key: string, values?: Record<string, unknown>) => {
          const value = resolve(namespace, key);
          if (typeof value !== 'string') return key;
          return formatMessage(value, values);
        }
    ),
  };
});

const krakow: PlaceFigures = {
  place: 'Kraków',
  slug: 'krakow',
  kind: 'city',
  region: 'małopolskie',
  district: '',
  district_slug: '',
  median_price_per_sqm: 15018.91,
  first_quartile_price_per_sqm: 11250.4,
  third_quartile_price_per_sqm: 19837.6,
  currency: 'PLN',
  source: 'rcn',
  confidence: 'high',
  sample_size: 1627,
  registered_count: 267603,
  comparison_area: 'Kraków',
  period_start: '2024-11-23',
  period_end: '2026-11-20',
  notes: [
    'Secondary market only (rynekWtorny).',
    'The register holds 267603 registered sale(s) between 2024-11-23 and 2026-11-20 for this place.',
  ],
  comparables: [
    {
      address: 'FLORIAŃSKA, 12, KRAKÓW',
      area_sqm: 48.5,
      price: 735000,
      price_per_sqm: 15155,
      transaction_date: '2026-10-30',
      rooms: 2,
      floor: null,
      deed_reference: '1234/2026',
    },
  ],
  districts: [
    { name: 'Old Town', slug: 'old-town' },
    { name: 'Podgórze', slug: 'podgorze' },
  ],
  by_size: [
    { area_from: 0, area_to: 40, median_price_per_sqm: 16663, sales: 411 },
    { area_from: 40, area_to: 60, median_price_per_sqm: 14242, sales: 597 },
    { area_from: 80, area_to: null, median_price_per_sqm: 13901, sales: 98 },
  ],
  by_year: [
    { first_day: '2025-12-27', last_day: '2026-11-20', median_price_per_sqm: 14806, sales: 847 },
    { first_day: '2024-12-27', last_day: '2025-12-23', median_price_per_sqm: 14503, sales: 780 },
  ],
  towns: [],
  county: null,
  accuracy: { tested: 200, answered: 0.961, median_error: 0.126 },
};

const krakowski: PlaceFigures = {
  ...krakow,
  place: 'krakowski',
  slug: 'powiat-krakowski',
  kind: 'county',
  comparison_area: 'powiat krakowski',
  districts: [],
  by_size: [],
  by_year: [],
  towns: [
    { name: 'Skawina', slug: 'skawina', median_price_per_sqm: 10016, sales: 194 },
    { name: 'Zielonki', slug: '', median_price_per_sqm: 14021, sales: 92 },
  ],
  accuracy: null,
};

const summary = (name: string, slug: string, more: Partial<PlaceSummary> = {}): PlaceSummary => ({
  name,
  slug,
  register_city: name.toUpperCase(),
  kind: 'city',
  region: 'małopolskie',
  sales: 200,
  last_sale: '2026-11-20',
  districts: [],
  ...more,
});

const places = [
  summary('Kraków', 'krakow'),
  summary('Warszawa', 'warszawa', { region: 'mazowieckie' }),
  summary('Skawina', 'skawina'),
  summary('krakowski', 'powiat-krakowski', { kind: 'county' }),
];

const show = async (figures: PlaceFigures, locale = 'en') =>
  render(await PlacePage({ locale, figures, crumbs: await placeCrumbs(locale, figures), places }));

describe('the page of a place', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (serverApi.fetchServerPlaceFigures as jest.Mock).mockResolvedValue(krakow);
  });

  it('shows what a square metre costs there', async () => {
    await show(krakow);

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Kraków');
    expect(screen.getByTestId('place-figures')).toHaveTextContent('15,019');
  });

  it('says how many sales the register holds and how many it measured on', async () => {
    await show(krakow);

    const figures = screen.getByTestId('place-figures');
    expect(figures).toHaveTextContent('267,603 registered sales');
    expect(figures).toHaveTextContent('1,627 registered sales');
  });

  it('names the period the sales cover', async () => {
    await show(krakow);

    expect(screen.getByTestId('place-figures')).toHaveTextContent('2024-11-23 → 2026-11-20');
  });

  it('lists the sales the figure is measured on', async () => {
    await show(krakow);

    const figures = screen.getByTestId('place-figures');
    expect(figures).toHaveTextContent('Floriańska 12, Kraków');
    expect(figures).toHaveTextContent('735,000');
  });

  it('links the districts of the city', async () => {
    await show(krakow);

    expect(screen.getByRole('link', { name: 'Old Town' })).toHaveAttribute(
      'href',
      '/en/valuation/krakow/old-town'
    );
  });

  it('tells the sizes and the years apart, each with its sales', async () => {
    await show(krakow);

    expect(screen.getByRole('row', { name: /^under 40 m² PLN\s16,663 411$/ })).toBeVisible();
    expect(screen.getByRole('row', { name: /^40 to 60 m² PLN\s14,242 597$/ })).toBeVisible();
    expect(screen.getByRole('row', { name: /^80 m² and more PLN\s13,901 98$/ })).toBeVisible();
    expect(
      screen.getByRole('row', { name: /^2025-12-27 → 2026-11-20 PLN\s14,806 847$/ })
    ).toBeVisible();
  });

  it('says how accurate the full analysis was in the county, or nothing', async () => {
    const { unmount } = await show(krakow);
    expect(screen.getByTestId('place-accuracy')).toHaveTextContent(
      'We tried it on 200 real sales of this county as if they had not happened yet, and it gave an answer for 96.1% of them. Half of the answers were within 12.6%'
    );
    unmount();

    await show(krakowski);
    expect(screen.queryByTestId('place-accuracy')).not.toBeInTheDocument();
  });

  it('calls a district by its own name on a page that is not English', async () => {
    await show({ ...krakow, district: 'Old Town', district_slug: 'old-town' }, 'pl');
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Stare Miasto, Kraków');
    expect(screen.getByRole('link', { name: 'Stare Miasto' })).toHaveAttribute(
      'href',
      '/pl/valuation/krakow/old-town'
    );
    expect(document.body).not.toHaveTextContent('Old Town');
  });

  it('answers the question about the price with the change of a year', async () => {
    await show(krakow);
    expect(
      screen.getByRole('heading', { name: 'What does a square metre of a flat cost?' })
    ).toBeVisible();
    expect(screen.getByTestId('place-change')).toHaveTextContent(
      /the median was PLN\s14,806 per m². That is 2.1% more than in the twelve before \(PLN\s14,503\)/
    );
  });

  it('says nothing about a year it has no sales for', async () => {
    await show({ ...krakow, by_year: [] });
    expect(screen.queryByTestId('place-change')).not.toBeInTheDocument();
  });

  it('names the streets a district is measured on, and keeps it out of search engines', async () => {
    const district = {
      ...krakow,
      district: 'Old Town',
      district_slug: 'old-town',
      streets: ['Floriańska', 'Grodzka'],
    };
    await show(district);
    expect(screen.getByTestId('place-streets')).toHaveTextContent('Floriańska, Grodzka');

    const { placeMetadata } = await import('@/components/valuation/place-page');
    expect((await placeMetadata('en', 'krakow')).robots).toBeUndefined();
    (serverApi.fetchServerPlaceFigures as jest.Mock).mockResolvedValue(district);
    expect((await placeMetadata('en', 'krakow', 'old-town')).robots).toEqual({
      index: false,
      follow: true,
    });
  });

  it('asks for a flat in this city', async () => {
    await show(krakow);
    expect(screen.getByLabelText('City')).toHaveValue('Kraków');
  });

  it('links the other places of the voivodeship, and no other', async () => {
    await show(krakow);
    const nearby = screen.getByRole('navigation', {
      name: 'Voivodeship małopolskie: other places',
    });
    expect(
      within(nearby)
        .getAllByRole('link')
        .map((link) => link.textContent)
    ).toEqual(['Skawina']);
  });
});

describe('the page of a county', () => {
  it('is called a county and lists its towns, linked when they have a page', async () => {
    await show(krakowski);

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Krakowski county: flat prices per square metre'
    );
    const towns = screen.getByRole('table', { name: 'Towns of the county' });
    expect(within(towns).getByRole('link', { name: 'Skawina' })).toHaveAttribute(
      'href',
      '/en/valuation/skawina'
    );
    expect(within(towns).getByText('Zielonki').closest('a')).toBeNull();
    // The name of a county is no city for the form.
    expect(screen.getByLabelText('City')).toHaveValue('');
  });

  it('is linked from its towns', async () => {
    await show({
      ...krakow,
      place: 'Skawina',
      slug: 'skawina',
      districts: [],
      county: { name: 'krakowski', slug: 'powiat-krakowski' },
    });
    expect(screen.getByRole('link', { name: 'All of krakowski county' })).toHaveAttribute(
      'href',
      '/en/valuation/powiat-krakowski'
    );
  });
});

describe('the structured data of a place', () => {
  const graphOf = async (
    figures: PlaceFigures,
    path: { place: string; district?: string }
  ): Promise<Record<string, unknown>[]> => {
    (serverApi.fetchServerPlaceFigures as jest.Mock).mockResolvedValue(figures);
    (serverApi.fetchServerPlaceCatalogue as jest.Mock).mockResolvedValue({ places });
    // The page under it is read in the tests above; a test cannot wait for it inside a route.
    const [script] = (await PlaceRoute({ locale: 'en', ...path })).props.children;
    return JSON.parse(script.props.dangerouslySetInnerHTML.__html)['@graph'];
  };

  it('is a set of data about the place, with its period and its source', async () => {
    const [data, place] = await graphOf(krakow, { place: 'krakow' });
    expect(data).toMatchObject({
      '@type': 'Dataset',
      url: 'https://demo.propvectorai.com/en/valuation/krakow',
      temporalCoverage: '2024-11-23/2026-11-20',
      variableMeasured: { value: 15019, unitText: 'PLN/m²' },
      spatialCoverage: { '@id': place['@id'] },
    });
    expect(place).toMatchObject({ '@type': 'Place', name: 'Kraków' });
  });

  it('sends another spelling of the link to the one address', async () => {
    (serverApi.fetchServerPlaceFigures as jest.Mock).mockResolvedValue({
      ...krakow,
      place: 'Warszawa',
      slug: 'warszawa',
    });
    await expect(PlaceRoute({ locale: 'en', place: 'warsaw' })).rejects.toThrow(
      'permanentRedirect:/en/valuation/warszawa'
    );
    const metadata = await generateMetadata({
      params: Promise.resolve({ locale: 'en', place: 'warsaw' }),
    });
    expect(metadata.alternates).toMatchObject({
      canonical: 'https://demo.propvectorai.com/en/valuation/warszawa',
    });
  });

  it('calls a county an administrative area', async () => {
    const [, place] = await graphOf(krakowski, { place: 'powiat-krakowski' });
    expect(place).toMatchObject({ '@type': 'AdministrativeArea', name: 'krakowski county' });
  });
});

describe('the directory of the places', () => {
  it('links every place under its voivodeship', async () => {
    (serverApi.fetchServerPlaceCatalogue as jest.Mock).mockResolvedValue({ places });
    const { container } = render(await PlaceDirectory({ locale: 'en' }));

    expect([...container.querySelectorAll('summary')].map((one) => one.textContent)).toEqual([
      'małopolskie3',
      'mazowieckie1',
    ]);
    expect([...container.querySelectorAll('a')].map((one) => one.getAttribute('href'))).toEqual([
      '/en/valuation/krakow',
      '/en/valuation/skawina',
      '/en/valuation/powiat-krakowski',
      '/en/valuation/warszawa',
    ]);
  });

  it('is not there without the register', async () => {
    (serverApi.fetchServerPlaceCatalogue as jest.Mock).mockResolvedValue(null);
    expect(await PlaceDirectory({ locale: 'en' })).toBeNull();
  });
});

describe('the metadata of a place', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (serverApi.fetchServerPlaceFigures as jest.Mock).mockResolvedValue(krakow);
  });

  it('names the place and points the canonical at it', async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ locale: 'en', place: 'krakow' }),
    });

    expect(String(metadata.title)).toContain('Kraków');
    const alternates = metadata.alternates as { canonical?: string };
    expect(alternates.canonical).toBe('https://demo.propvectorai.com/en/valuation/krakow');
  });

  it('keeps a place the register holds nothing for out of the index', async () => {
    (serverApi.fetchServerPlaceFigures as jest.Mock).mockResolvedValue(null);

    const metadata = await generateMetadata({
      params: Promise.resolve({ locale: 'en', place: 'wroclaw' }),
    });

    expect(metadata.robots).toMatchObject({ index: false, follow: true });
  });
});
