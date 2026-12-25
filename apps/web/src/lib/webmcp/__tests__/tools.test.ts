import { ApiError } from '@/lib/api/client';
import * as properties from '@/lib/api/properties';
import * as search from '@/lib/api/search';
import { calculateMortgage } from '@/lib/mortgage';

import { buildTools, MAX_ANSWER } from '../tools';

jest.mock('@/lib/api/search');
jest.mock('@/lib/api/properties');

const tools = buildTools('en');
const tool = (name: string) => tools.find((entry) => entry.name === name)!;
const run = async (name: string, input: Record<string, unknown> = {}) =>
  JSON.parse(await tool(name).execute(input));

const LISTING = {
  id: 'prop-1',
  title: 'Sunny flat',
  city: 'Kraków',
  property_type: 'apartment',
  listing_type: 'sale',
  price: 500000,
  currency: 'PLN',
  rooms: 2,
  area_sqm: 50,
  description: 'x'.repeat(5000),
};

function mockRegister() {
  (global.fetch as jest.Mock).mockImplementation(async (url: string) => {
    const body = url.endsWith('/places')
      ? {
          places: [
            { name: 'Kraków', slug: 'krakow', register_city: 'KRAKÓW' },
            { name: 'Warszawa', slug: 'warszawa', register_city: 'WARSZAWA' },
          ],
        }
      : {
          place: url.endsWith('/warszawa') ? 'Warszawa' : 'Kraków',
          slug: url.split('/').pop(),
          median_price_per_sqm: 14955.75,
          first_quartile_price_per_sqm: 12881.02,
          third_quartile_price_per_sqm: 17421.6,
          currency: 'PLN',
          sample_size: 7238,
          period_start: '2026-07-09',
          period_end: '2026-12-04',
        };
    return new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    });
  });
}

describe('the WebMCP tools', () => {
  beforeEach(() => jest.clearAllMocks());

  it('are few, only read, and fit the size an agent is asked to load', () => {
    expect(tools.length).toBeLessThanOrEqual(10);
    expect(new Set(tools.map((entry) => entry.name)).size).toBe(tools.length);
    for (const entry of tools) {
      expect(entry.name).toMatch(/^[a-z_]{3,30}$/);
      expect(entry.description.length).toBeLessThanOrEqual(500);
      expect(entry.annotations.readOnlyHint).toBe(true);
      expect(entry.annotations.consequentialHint).toBeUndefined();
      expect(entry.inputSchema.additionalProperties).toBe(false);
      for (const [name, schema] of Object.entries(entry.inputSchema.properties)) {
        expect(name.length).toBeLessThanOrEqual(30);
        expect(String(schema.description).length).toBeLessThanOrEqual(150);
      }
      for (const required of entry.inputSchema.required ?? []) {
        expect(entry.inputSchema.properties).toHaveProperty(required);
      }
    }
  });

  it('mark the answers that carry text the site did not write', () => {
    expect(tool('search_properties').annotations.untrustedContentHint).toBe(true);
    expect(tool('get_property_details').annotations.untrustedContentHint).toBe(true);
  });

  it('search asks the search the page asks, and says the catalogue is a demo', async () => {
    (search.searchProperties as jest.Mock).mockResolvedValue({
      results: Array.from({ length: 9 }, () => ({ score: 1, property: LISTING })),
      parsed: { city: 'Kraków', max_price: 700000, rooms: null },
    });
    const result = await run('search_properties', { query: 'flat in Kraków', max_price: 700000 });
    expect(search.searchProperties).toHaveBeenCalledWith({
      query: 'flat in Kraków',
      limit: 5,
      filters: { max_price: 700000 },
    });
    expect(result.understood).toEqual({ city: 'Kraków', max_price: 700000 });
    expect(result.matches).toHaveLength(5);
    expect(result.matches[0].url).toMatch(/\/en\/property\/prop-1$/);
    expect(result.note).toMatch(/Demo catalogue/);
  });

  it('a long description does not make a long answer', async () => {
    (properties.getProperty as jest.Mock).mockResolvedValue(LISTING);
    const raw = await tool('get_property_details').execute({ id: 'prop-1' });
    expect(raw.length).toBeLessThanOrEqual(MAX_ANSWER);
    expect(JSON.parse(raw).price_per_m2).toBe(10000);
  });

  it('the official price names its sales, its period and its source, in any spelling of the city', async () => {
    mockRegister();
    for (const city of ['Kraków', 'krakow', 'Cracow']) {
      expect(await run('get_official_price', { city })).toMatchObject({
        city: 'Kraków',
        median_per_m2: 14956,
        sales: 7238,
        period: ['2026-07-09', '2026-12-04'],
      });
    }
    expect((await run('get_official_price', { city: 'Warsaw' })).city).toBe('Warszawa');
  });

  it('says which cities the register covers instead of guessing a price', async () => {
    mockRegister();
    expect(await run('get_official_price', { city: 'Berlin' })).toEqual({
      error: expect.any(String),
      covered: '2 places; the biggest: Kraków, Warszawa',
    });
  });

  it('the mortgage is the page\'s own calculation, with its assumptions', async () => {
    const result = await run('estimate_mortgage', { price: 500000, years: 20 });
    expect(result.monthly_payment).toBe(
      Math.round(calculateMortgage({ propertyPrice: 500000, loanYears: 20 }).monthlyPayment)
    );
    expect(result.assumed.years).toBe(20);
  });

  it('answers a failure in words instead of throwing at the agent', async () => {
    (properties.getProperty as jest.Mock).mockRejectedValue(new ApiError('gone', 404));
    expect((await run('get_property_details', { id: 'x' })).error).toMatch(/Nothing was found/);
    (search.getCatalogueStats as jest.Mock).mockRejectedValue(new Error('network'));
    expect((await run('get_city_market')).error).toMatch(/did not answer/);
  });

  it.each([
    ['search_properties', { query: '' }],
    ['get_property_details', {}],
    ['estimate_mortgage', { price: -5 }],
    ['estimate_mortgage', { price: 'a lot' }],
  ])('%s refuses an input it cannot use without calling anything', async (name, input) => {
    expect(await run(name, input)).toHaveProperty('error');
    expect(search.searchProperties).not.toHaveBeenCalled();
    expect(properties.getProperty).not.toHaveBeenCalled();
  });

  it('the city market is rounded, and a city without sales or rents names none', async () => {
    (search.getCatalogueStats as jest.Mock).mockResolvedValue({
      total: 12,
      currencies: ['PLN'],
      cities: [
        {
          name: 'Kraków',
          count: 9,
          sale: { median_price: 700000.4, median_price_per_sqm: 14000.6 },
          rent: { median_rent: 3500.2 },
        },
        { name: 'Łódź', count: 3 },
      ],
    });
    const result = await run('get_city_market');
    expect(result.listings).toBe(12);
    expect(result.cities).toEqual([
      { name: 'Kraków', listings: 9, sale_median: 700000, sale_per_m2: 14001, rent_median: 3500 },
      { name: 'Łódź', listings: 3 },
    ]);
  });

  it('an answer over the budget is a short sentence, not a cut-off one', async () => {
    (search.getCatalogueStats as jest.Mock).mockResolvedValue({
      total: 1,
      cities: Array.from({ length: 10 }, () => ({ name: 'x'.repeat(200), count: 1 })),
    });
    expect(await run('get_city_market')).toEqual({
      error: expect.stringMatching(/too long/),
      url: expect.stringContaining('/city-overview'),
    });
  });
});
