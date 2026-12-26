import { isRentalListing } from '@/lib/format';
import type { CatalogueStats, SearchResultItem } from '@/lib/types';

/**
 * The catalogue of cities the overview reads.
 *
 * The eight cities are the ones the demo catalogue serves, plus the four that
 * are on the map but hold nothing yet. A city with no listings is still a
 * row: the point of the route is what the catalogue covers and what it does
 * not, and a row that is simply missing says nothing.
 *
 * The coordinates are the cities' own - a map of Poland does not need the
 * catalogue to tell it where Warsaw is.
 */
export interface CityCatalogueEntry {
  /** The name the catalogue knows the city by. */
  name: string;
  /** The name the city is written with in the interface. */
  label: string;
  lat: number;
  lon: number;
}

export const CITY_CATALOGUE: CityCatalogueEntry[] = [
  { name: 'Warsaw', label: 'Warsaw', lat: 52.2297, lon: 21.0122 },
  { name: 'Krakow', label: 'Kraków', lat: 50.0647, lon: 19.945 },
  { name: 'Wroclaw', label: 'Wrocław', lat: 51.1079, lon: 17.0385 },
  { name: 'Gdansk', label: 'Gdańsk', lat: 54.352, lon: 18.6466 },
  { name: 'Poznan', label: 'Poznań', lat: 52.4064, lon: 16.9252 },
  { name: 'Lodz', label: 'Łódź', lat: 51.7592, lon: 19.456 },
  { name: 'Katowice', label: 'Katowice', lat: 50.2649, lon: 19.0238 },
  { name: 'Lublin', label: 'Lublin', lat: 51.2465, lon: 22.5684 },
];

/** The city in the words of the page. One of ours has a Polish name of its own. */
export function cityLabel(label: string, locale: string): string {
  return locale === 'pl' && label === 'Warsaw' ? 'Warszawa' : label;
}

export interface CityMarketSummary {
  /** The name the catalogue knows the city by. */
  city: string;
  /** The city as the catalogue's statistics spell it ('Kraków', 'Łódź'). */
  catalogueName?: string;
  /** The name the city is written with in the interface. */
  label: string;
  country: string;
  /** How many listings the catalogue holds for the city. */
  listingCount: number;
  /** The average asking price of the SALES, or null when there are none. */
  avgPrice: number | null;
  /** The median asking price of the sales - the figure the ledger shows. */
  medianPrice: number | null;
  /** The cheapest and the dearest sale. */
  minPrice: number | null;
  maxPrice: number | null;
  /** The median sale price per m², or null when no sale carries an area. */
  pricePerSqm: number | null;
  /** How many of the listings are sales - the sample behind the medians. */
  saleCount: number | null;
  /** The median monthly rent, kept apart from the sales. */
  rentMedian: number | null;
  rentCount: number | null;
  /** When the listings behind the figures were listed. */
  periodFrom?: string | null;
  periodTo?: string | null;
  /**
   * Whether sales and rents are known apart. A catalogue that reports only
   * a count leaves this false, and the ledger shows the count alone - never
   * an average over sales and rents mixed together.
   */
  split: boolean;
  /** The currency the listings of this city are priced in. */
  currency?: string;
  lat: number;
  lon: number;
}

/**
 * The name of a city in a form two spellings can be compared by.
 *
 * The catalogue writes 'Kraków', the route's own catalogue writes 'Krakow',
 * and both are the same city.
 */
function cityKey(name: string): string {
  // The combining marks the Polish letters carry, so that the two
  // spellings of a Polish city are one name. `ł` does not decompose into a
  // base letter, so it is folded by hand - otherwise `Łódź` and `Lodz` are
  // two different cities and the row of the city shows zero listings.
  const transliterations: Record<string, string> = {
    ł: 'l',
    ó: 'o',
    ą: 'a',
    ć: 'c',
    ę: 'e',
    ń: 'n',
    ś: 's',
    ź: 'z',
    ż: 'z',
  };
  const folded = name
    .toLowerCase()
    .trim()
    .replace(/[łóąćęńśźż]/g, (char) => transliterations[char] ?? char);
  const combining = new RegExp('[\u0300-\u036f]', 'g');
  return folded.normalize('NFD').replace(combining, '');
}

/**
 * The listings of one city out of a search that answered with more.
 *
 * The search answers by meaning, so a query for one city can answer with
 * listings of another. A number taken from such an answer belongs to the
 * search, not to the city - so the listings are counted by the city they
 * are actually in.
 */
export function listingsInCity(
  city: CityCatalogueEntry,
  results: SearchResultItem[]
): SearchResultItem[] {
  const wanted = new Set([cityKey(city.name), cityKey(city.label)]);
  return results.filter((item) => {
    const name = item.property?.city;
    return typeof name === 'string' && wanted.has(cityKey(name));
  });
}

/**
 * What one city is worth, computed from the listings it has.
 *
 * Every number here comes out of the listings themselves: the average, the
 * smallest and the largest price, and the price per square metre. A city the
 * catalogue holds nothing for gets nulls, not zeroes - a zero average would
 * read as "the market is worth nothing", and the difference matters.
 *
 * The count of the listings is the catalogue's own when it is given: the
 * search answers with what it found, not with what the city holds.
 */
/** The median of a list of numbers; an even count takes the middle pair. */
export function median(values: number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

export function summariseCity(
  city: string,
  results: SearchResultItem[],
  listingCount?: number
): CityMarketSummary {
  const entry = CITY_CATALOGUE.find((c) => c.name === city) ?? {
    name: city,
    label: city,
    lat: 52.2297,
    lon: 21.0122,
  };

  // A rent and a sale are different quantities: every price figure below is
  // taken over the sales only, and the rents get their own median.
  const sales = results.filter((item) => !isRentalListing(item.property));
  const rents = results.filter((item) => isRentalListing(item.property));

  const prices = sales
    .map((item) => item.property?.price)
    .filter((price): price is number => typeof price === 'number' && price > 0);

  const perSqm = sales
    .map((item) => item.property)
    .filter(
      (property): property is NonNullable<typeof property> =>
        typeof property?.price === 'number' &&
        property.price > 0 &&
        typeof property.area_sqm === 'number' &&
        property.area_sqm > 0
    )
    .map((property) => (property.price as number) / (property.area_sqm as number));

  const rentPrices = rents
    .map((item) => item.property?.price)
    .filter((price): price is number => typeof price === 'number' && price > 0);

  const currency = results.find((item) => item.property?.currency)?.property?.currency;
  const perSqmMedian = median(perSqm);

  return {
    city: entry.name,
    label: entry.label,
    country: results[0]?.property?.country ?? 'Poland',
    listingCount: listingCount ?? results.length,
    avgPrice: prices.length ? Math.round(prices.reduce((a, b) => a + b, 0) / prices.length) : null,
    medianPrice: median(prices),
    minPrice: prices.length ? Math.min(...prices) : null,
    maxPrice: prices.length ? Math.max(...prices) : null,
    pricePerSqm: perSqmMedian === null ? null : Math.round(perSqmMedian),
    saleCount: sales.length,
    rentMedian: median(rentPrices),
    rentCount: rents.length,
    split: true,
    currency,
    lat: entry.lat,
    lon: entry.lon,
  };
}

/**
 * The summaries straight from the catalogue's own statistics.
 *
 * One request instead of a search per city: the server reports each city's
 * count, and - once it splits them - the sale and the rent figures apart.
 * A server that reports only the count gives rows with the count and no
 * price at all (`split: false`), never an average of sales and rents mixed.
 */
export function summariseFromStats(stats: CatalogueStats | null | undefined): CityMarketSummary[] {
  const byKey = new Map((stats?.cities ?? []).map((city) => [cityKey(city.name), city]));
  return CITY_CATALOGUE.map((entry) => {
    const row = byKey.get(cityKey(entry.name)) ?? byKey.get(cityKey(entry.label));
    const split = Boolean(row && ('sale' in row || 'rent' in row));
    const sale = row?.sale ?? null;
    const rent = row?.rent ?? null;
    return {
      city: entry.name,
      catalogueName: row?.name ?? entry.name,
      label: entry.label,
      country: 'Poland',
      listingCount: row?.count ?? 0,
      avgPrice: null,
      medianPrice: sale?.median_price ?? null,
      minPrice: sale?.min_price ?? null,
      maxPrice: sale?.max_price ?? null,
      pricePerSqm:
        typeof sale?.median_price_per_sqm === 'number'
          ? Math.round(sale.median_price_per_sqm)
          : null,
      saleCount: split ? (sale?.count ?? 0) : null,
      rentMedian: rent?.median_rent ?? null,
      rentCount: split ? (rent?.count ?? 0) : null,
      periodFrom: row?.period?.from ?? null,
      periodTo: row?.period?.to ?? null,
      split,
      currency: row?.currency ?? stats?.currencies?.[0],
      lat: entry.lat,
      lon: entry.lon,
    };
  });
}

/**
 * The summaries of the whole catalogue, in the catalogue's order.
 *
 * Cities the catalogue holds nothing for are kept, with null numbers - the
 * route says what is missing as plainly as what is there.
 *
 * The counts are the catalogue's own, keyed by the name the catalogue writes
 * the city with.
 */
export function summariseCities(
  listingsByCity: Record<string, SearchResultItem[]>,
  counts: Record<string, number> = {}
): CityMarketSummary[] {
  return CITY_CATALOGUE.map((city) => {
    const count = counts[city.name] ?? counts[city.label];
    return summariseCity(city.name, listingsByCity[city.name] ?? [], count);
  });
}

/**
 * The highest price any city in the catalogue reaches.
 *
 * It is the scale of the price-range bar: one ceiling for every city, so the
 * bars of two cities can be read against each other.
 */
export function priceScale(summaries: CityMarketSummary[]): number {
  const highest = summaries.reduce((max, summary) => Math.max(max, summary.maxPrice ?? 0), 0);
  return highest > 0 ? highest : 1;
}

/**
 * The currency unit a price is written in.
 *
 * The interface says the unit once, in the note under the ledger, and the
 * numbers stay bare - the same way the prototype writes them.
 */
export function currencyUnit(currency?: string): string {
  switch (currency) {
    case 'PLN':
      return 'zł';
    case 'EUR':
      return '€';
    case 'USD':
      return '$';
    default:
      return currency ?? '—';
  }
}
