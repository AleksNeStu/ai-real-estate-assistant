import { ApiError, buildHeaders, getApiUrl, handleResponse, safeFetch } from '@/lib/api/client';
import type { PlaceCatalogue, PlaceFigures } from '@/lib/api/places';
import { getProperty } from '@/lib/api/properties';
import { getCatalogueStats, searchProperties } from '@/lib/api/search';
import { calculateMortgage, MORTGAGE_DEFAULTS } from '@/lib/mortgage';
import { absoluteUrl } from '@/lib/site';
import type { Property } from '@/lib/types';

import type { WebMcpTool } from './types';

/**
 * The tools this site offers an agent in the visitor's browser.
 *
 * Five questions a buyer asks, each answered by the function the page itself
 * calls, so an agent and a reader get the same number. All five only read.
 * Nothing that writes, signs in or costs money is a tool: that stays with
 * the person.
 *
 * Every answer is short JSON with the page it came from, and it says what a
 * reader of that page is told - the listings are a demo catalogue, a price
 * from the register names its sales and its period.
 */

/** The size an answer keeps under: an agent pays for every character. */
export const MAX_ANSWER = 1500;
const MAX_LISTINGS = 5;
/** Under this many sales a median is named with a warning. */
const SMALL_SAMPLE = 30;
const DEMO_NOTE = 'Demo catalogue: seeded listings and past register deeds, not live offers.';

/** The answer as text, never longer than the budget. */
function answer(value: Record<string, unknown>): string {
  const text = JSON.stringify(value);
  return text.length <= MAX_ANSWER
    ? text
    : JSON.stringify({ error: 'The answer is too long. Ask for less.', url: value.url });
}

const text = (value: unknown, max = 200): string =>
  typeof value === 'string' ? value.trim().slice(0, max) : '';

function positive(value: unknown): number | undefined {
  const number = typeof value === 'number' ? value : Number(value);
  return Number.isFinite(number) && number > 0 ? number : undefined;
}

/** "Kraków", "krakow" and "KRAKÓW" are one city. */
function fold(value: string): string {
  return value
    .toLowerCase()
    .replace(/ł/g, 'l')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .trim();
}

/** The English names of cities the register spells in Polish. */
const ENGLISH_NAMES: Record<string, string> = { warsaw: 'warszawa', cracow: 'krakow' };

function listing(property: Property, locale: string) {
  return {
    id: property.id,
    title: text(property.title, 90),
    city: property.city,
    district: property.district || undefined,
    price: property.price,
    currency: property.currency,
    kind: property.listing_type,
    rooms: property.rooms,
    area_m2: property.area_sqm,
    url: absoluteUrl(`/${locale}/property/${property.id}`),
  };
}

async function read<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await safeFetch(`${getApiUrl()}${path}`, { headers: buildHeaders(), signal });
  return handleResponse<T>(response);
}

/**
 * A tool never throws at the agent: "execution failed" tells it nothing, and
 * it answers by trying again. A listing that is not there and a service that
 * is down are two different sentences.
 */
function withPlainErrors(tool: WebMcpTool): WebMcpTool {
  return {
    ...tool,
    async execute(input, context) {
      try {
        return await tool.execute(input ?? {}, context);
      } catch (error) {
        const missing = error instanceof ApiError && error.status === 404;
        return answer({
          error: missing
            ? 'Nothing was found for this request.'
            : 'The service did not answer. Try once more in a minute.',
        });
      }
    },
  };
}

export function buildTools(locale: string): WebMcpTool[] {
  const readOnly = { readOnlyHint: true };
  const readsListings = { readOnlyHint: true, untrustedContentHint: true };

  const tools: WebMcpTool[] = [
    {
      name: 'search_properties',
      description:
        'Finds homes in the demo catalogue from one plain sentence, for example "two-room flat with a balcony in Kraków under 700k". Returns the filters it understood and the best matches with price and link. Use it when a person describes the home they want.',
      inputSchema: {
        type: 'object',
        properties: {
          query: {
            type: 'string',
            description: 'What the person is looking for, in their own words.',
            minLength: 3,
            maxLength: 200,
          },
          max_price: { type: 'number', description: 'The most to pay, in PLN.', minimum: 1 },
        },
        required: ['query'],
        additionalProperties: false,
      },
      annotations: readsListings,
      async execute(input) {
        const query = text(input.query);
        if (query.length < 3) return answer({ error: 'Describe the home in a few words.' });
        const maxPrice = positive(input.max_price);
        const found = await searchProperties({
          query,
          limit: MAX_LISTINGS,
          ...(maxPrice ? { filters: { max_price: maxPrice } } : {}),
        });
        return answer({
          understood: Object.fromEntries(
            Object.entries(found.parsed ?? {}).filter(([, value]) => value !== null)
          ),
          matches: found.results
            .slice(0, MAX_LISTINGS)
            .map(({ property }) => listing(property, locale)),
          note: DEMO_NOTE,
          url: absoluteUrl(`/${locale}/search?q=${encodeURIComponent(query)}`),
        });
      },
    },
    {
      name: 'get_property_details',
      description:
        'Returns one listing by its id: price, price per square metre, size, rooms, floor, year and address. Use it after search_properties, with an id from its answer.',
      inputSchema: {
        type: 'object',
        properties: {
          id: {
            type: 'string',
            description: 'The listing id, for example "prop-0049".',
            maxLength: 80,
          },
        },
        required: ['id'],
        additionalProperties: false,
      },
      annotations: readsListings,
      async execute(input) {
        const id = text(input.id, 80);
        if (!id) return answer({ error: 'Pass the id of a listing.' });
        const property = await getProperty(id);
        const sale = property.listing_type === 'sale';
        return answer({
          ...listing(property, locale),
          address: text(property.address, 120) || undefined,
          price_per_m2:
            sale && property.price && property.area_sqm
              ? Math.round(property.price / property.area_sqm)
              : undefined,
          floor: property.floor,
          year_built: property.year_built,
          description: text(property.description, 300) || undefined,
          note: DEMO_NOTE,
        });
      },
    },
    {
      name: 'get_official_price',
      description:
        'Returns what a square metre sold for in a Polish city: the median and the middle half of registered notarial sales, with the number of sales and the period. Use it to check whether an asking price is fair.',
      inputSchema: {
        type: 'object',
        properties: {
          city: {
            type: 'string',
            description: 'A Polish city, for example "Kraków".',
            maxLength: 60,
          },
        },
        required: ['city'],
        additionalProperties: false,
      },
      annotations: readOnly,
      async execute(input, context) {
        const wanted = fold(text(input.city, 60));
        const { places } = await read<PlaceCatalogue>('/places', context?.signal);
        const slug = ENGLISH_NAMES[wanted] ?? wanted;
        const place = places.find(
          (entry) =>
            entry.slug === slug ||
            fold(entry.name) === wanted ||
            fold(entry.register_city) === wanted
        );
        if (!place) {
          return answer({
            error: 'The register does not cover this city.',
            covered: `${places.length} places; the biggest: ${places
              .slice(0, 20)
              .map((entry) => entry.name)
              .join(', ')}`,
          });
        }
        const figures = await read<PlaceFigures>(`/places/${place.slug}`, context?.signal);
        const round = (value: number | null) => (value === null ? null : Math.round(value));
        return answer({
          city: figures.place,
          median_per_m2: round(figures.median_price_per_sqm),
          middle_half_per_m2: [
            round(figures.first_quartile_price_per_sqm),
            round(figures.third_quartile_price_per_sqm),
          ],
          currency: figures.currency,
          sales: figures.sample_size,
          period: [figures.period_start, figures.period_end],
          ...(figures.sample_size < SMALL_SAMPLE
            ? { warning: 'Very few sales: too small a sample to judge a price by.' }
            : {}),
          source: 'Rejestr Cen Nieruchomości, the official register of notarial prices',
          url: absoluteUrl(`/${locale}/valuation/${figures.slug}`),
        });
      },
    },
    {
      name: 'get_city_market',
      description:
        'Returns how many demo listings each city holds, with the median sale price, price per square metre and rent. Use it to compare cities or to see where the demo has listings.',
      inputSchema: { type: 'object', properties: {}, additionalProperties: false },
      annotations: readOnly,
      async execute() {
        const stats = await getCatalogueStats();
        return answer({
          listings: stats.total,
          cities: stats.cities.slice(0, 10).map((city) => ({
            name: city.name,
            listings: city.count,
            sale_median: city.sale?.median_price ? Math.round(city.sale.median_price) : undefined,
            sale_per_m2: city.sale?.median_price_per_sqm
              ? Math.round(city.sale.median_price_per_sqm)
              : undefined,
            rent_median: city.rent?.median_rent ? Math.round(city.rent.median_rent) : undefined,
          })),
          currency: stats.currencies?.[0],
          note: DEMO_NOTE,
          url: absoluteUrl(`/${locale}/city-overview`),
        });
      },
    },
    {
      name: 'estimate_mortgage',
      description:
        'Estimates the monthly mortgage payment for a price, with the down payment, rate and term. An estimate for comparing homes, not a lending offer.',
      inputSchema: {
        type: 'object',
        properties: {
          price: { type: 'number', description: 'The price of the home.', minimum: 1 },
          down_payment_percent: {
            type: 'number',
            description: `Share paid up front, in percent. Default ${MORTGAGE_DEFAULTS.downPaymentPercent}.`,
            minimum: 0,
            maximum: 99,
          },
          interest_rate: {
            type: 'number',
            description: `Yearly rate, in percent. Default ${MORTGAGE_DEFAULTS.interestRate}.`,
            minimum: 0,
            maximum: 30,
          },
          years: {
            type: 'integer',
            description: `Term in years. Default ${MORTGAGE_DEFAULTS.loanYears}.`,
            minimum: 1,
            maximum: 40,
          },
        },
        required: ['price'],
        additionalProperties: false,
      },
      annotations: readOnly,
      async execute(input) {
        const price = positive(input.price);
        if (!price) return answer({ error: 'Pass the price of the home.' });
        const within = (value: unknown, fallback: number, min: number, max: number) => {
          const number = value === undefined ? fallback : Number(value);
          return Number.isFinite(number) ? Math.min(max, Math.max(min, number)) : fallback;
        };
        const terms = {
          downPaymentPercent: within(
            input.down_payment_percent,
            MORTGAGE_DEFAULTS.downPaymentPercent,
            0,
            99
          ),
          interestRate: within(input.interest_rate, MORTGAGE_DEFAULTS.interestRate, 0, 30),
          loanYears: within(input.years, MORTGAGE_DEFAULTS.loanYears, 1, 40),
        };
        const result = calculateMortgage({ propertyPrice: price, ...terms });
        return answer({
          monthly_payment: Math.round(result.monthlyPayment),
          loan: Math.round(result.loanAmount),
          down_payment: Math.round(result.downPayment),
          total_interest: Math.round(result.totalInterest),
          assumed: {
            down_payment_percent: terms.downPaymentPercent,
            interest_rate: terms.interestRate,
            years: terms.loanYears,
          },
          note: 'An estimate, not a lending offer.',
          url: absoluteUrl(`/${locale}/tools`),
        });
      },
    },
  ];
  return tools.map(withPlainErrors);
}
