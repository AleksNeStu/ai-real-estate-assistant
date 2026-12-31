/**
 * The server-side reading of the catalogue.
 *
 * The browser reaches the backend through the Next.js proxy (`/api/v1` on the
 * same origin). A server component has no browser and no same-origin to lean
 * on: it talks to the backend directly, over the deployment's own network -
 * `BACKEND_API_URL` inside the compose network, the public API URL outside
 * it.
 *
 * The property page reads its listing here, on the server, so the page that
 * a crawler receives already carries the listing: its title, its price, its
 * address, its structured data. Before this, the page was a client component
 * that fetched after the fact, and a crawler that did not run the JavaScript
 * saw an empty shell.
 *
 * Every read here is best-effort: a catalogue that cannot be reached must not
 * take the page down with it. The caller decides what to do with a `null`.
 */

import type {
  AgentProfileListResponse,
  CatalogueStats,
  MarketIndicators,
  MarketTrends,
  Property,
  SharedCMAReport,
  SharedShortlist,
  SharedValuation,
} from '../types';
import type { PlaceCatalogue, PlaceFigures } from './places';
import type { ValuationResponse } from './tools';
import type { ValuationSubject } from '../valuation-slug';

/** The backend's API root, for a server-side read. */
export function serverApiUrl(): string {
  const internal = process.env.BACKEND_API_URL?.trim();
  if (internal) return internal.replace(/\/$/, '');
  const publicUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (publicUrl && publicUrl.startsWith('http')) return publicUrl.replace(/\/$/, '');
  return 'http://localhost:8000/api/v1';
}

/**
 * One listing, read on the server, and why there is none when there is none.
 *
 * The two empty answers are different pages: a listing the catalogue does not
 * hold is a 404, a catalogue that cannot be reached is not. Answering 404 for
 * an outage would tell a search engine to drop every listing of the site.
 */
export type ServerPropertyResult =
  | { status: 'found'; property: Property }
  | { status: 'missing' }
  | { status: 'unreachable' };

export async function readServerProperty(propertyId: string): Promise<ServerPropertyResult> {
  if (!propertyId) return { status: 'missing' };
  try {
    const response = await fetch(
      `${serverApiUrl()}/properties/${encodeURIComponent(propertyId)}`,
      {
        headers: { Accept: 'application/json' },
        // The catalogue of a deployment changes; a page that names one listing
        // may be asked for again long after it was rendered.
        next: { revalidate: 300 },
        signal: AbortSignal.timeout(10_000),
      },
    );
    if (response.status === 404) return { status: 'missing' };
    if (!response.ok) return { status: 'unreachable' };
    const data = (await response.json()) as Property;
    return data && typeof data === 'object'
      ? { status: 'found', property: data }
      : { status: 'unreachable' };
  } catch {
    return { status: 'unreachable' };
  }
}

/**
 * What stands behind a share link. Never cached: a link that was taken back
 * must not open once more from memory.
 */
async function readShared<T>(
  what: 'cma' | 'shortlists' | 'valuations',
  token: string,
): Promise<T | 'missing' | 'unreachable'> {
  try {
    const response = await fetch(`${serverApiUrl()}/${what}/shared/${encodeURIComponent(token)}`, {
      headers: { Accept: 'application/json' },
      cache: 'no-store',
      signal: AbortSignal.timeout(10_000),
    });
    if (response.status === 404) return 'missing';
    return response.ok ? ((await response.json()) as T) : 'unreachable';
  } catch {
    return 'unreachable';
  }
}

export const readSharedReport = (token: string) => readShared<SharedCMAReport>('cma', token);

export const readSharedShortlist = (token: string) =>
  readShared<SharedShortlist>('shortlists', token);

export const readSharedValuation = (token: string) =>
  readShared<SharedValuation>('valuations', token);

/**
 * A public read of the API for a page's first paint.
 *
 * The page used to arrive as a skeleton and ask for its data from the
 * browser: a reader without scripts, and every crawler that does not run
 * them, got a page with no content. `null` means "ask from the browser, as
 * before" - a server read never takes a page down.
 */
async function readForFirstPaint<T>(path: string, revalidate = 300): Promise<T | null> {
  try {
    const response = await fetch(`${serverApiUrl()}${path}`, {
      headers: readHeaders(),
      next: { revalidate },
      signal: AbortSignal.timeout(4000),
    });
    if (!response.ok) return null;
    const data = (await response.json()) as T;
    return data && typeof data === 'object' ? data : null;
  } catch {
    return null;
  }
}

/** What the catalogue holds, city by city. */
export const fetchServerCatalogueStats = () =>
  readForFirstPaint<CatalogueStats>('/catalogue/stats');

/** The market page's default view: a year of sales, month by month, every city. */
export async function fetchServerMarket(): Promise<{
  trends: MarketTrends | null;
  indicators: MarketIndicators | null;
}> {
  const [trends, indicators] = await Promise.all([
    readForFirstPaint<MarketTrends>('/market/trends?interval=month&months_back=12&listing_type=sale'),
    readForFirstPaint<MarketIndicators>('/market/indicators?listing_type=sale'),
  ]);
  return { trends, indicators };
}

/** The agent directory's default view. */
export const fetchServerAgents = (sortBy: string, pageSize: number) =>
  readForFirstPaint<AgentProfileListResponse>(
    `/agents?page=1&page_size=${pageSize}&sort_by=${encodeURIComponent(sortBy)}`
  );

/**
 * The comparables of one listing, read on the server.
 */
export async function fetchServerRelated(
  propertyId: string,
  limit = 3,
): Promise<Property[]> {
  try {
    const response = await fetch(
      `${serverApiUrl()}/properties/${encodeURIComponent(propertyId)}/related?limit=${limit}`,
      {
        headers: { Accept: 'application/json' },
        next: { revalidate: 300 },
        signal: AbortSignal.timeout(10_000),
      },
    );
    if (!response.ok) return [];
    const data = (await response.json()) as { properties?: Property[] };
    return Array.isArray(data?.properties) ? data.properties : [];
  } catch {
    return [];
  }
}

/**
 * The key the server-side read carries.
 *
 * The browser never sees it: the proxy injects it on the way in, and the
 * server-side read injects it on the way to the backend. A deployment that
 * has none reads the catalogue's public routes and gets nothing from the
 * tools - which is the same thing the proxy does.
 */
function serverApiKey(): string | undefined {
  const primary = process.env.API_ACCESS_KEY?.trim();
  if (primary) return primary;
  const rotated = process.env.API_ACCESS_KEYS?.split(',')
    .map((value) => value.trim())
    .find((value) => Boolean(value));
  return rotated || undefined;
}

/** What a read of the server carries: the answer it wants, and the key where there is one. */
function readHeaders(): Record<string, string> {
  const key = serverApiKey();
  return { Accept: 'application/json', ...(key ? { 'X-API-Key': key } : {}) };
}

/**
 * One valuation, read on the server.
 *
 * The shareable valuation page renders its answer on the server, so a crawler
 * that does not run the JavaScript receives the number, the sales it rests on
 * and the period they cover - not an empty shell.
 *
 * Returns `null` when the register cannot answer for that place: the
 * endpoint answers 404 when it holds too few sales to price anything, and
 * that is a page without an estimate, not an error.
 *
 * Every other failure throws, and is not remembered. It used to read as "too few
 * sales" as well, so a refused key looked like an empty market.
 *
 * The answer is held for a minute. A page reads it twice - once for its
 * metadata, once for its body - and the register does not move that fast;
 * without the hold the register would be read twice for one page view.
 */
const VALUATION_MEMO_TTL_MS = 60_000;
const VALUATION_MEMO_MAX = 500;
const valuationMemo = new Map<string, { at: number; value: ValuationResponse | null }>();

export async function fetchServerValuation(
  subject: ValuationSubject,
): Promise<ValuationResponse | null> {
  const city = subject.city?.trim();
  if (!city) return null;

  const street = subject.street?.trim();
  const key = serverApiKey();
  const memoKey = [city, street ?? '', subject.area_sqm ?? '', subject.rooms ?? ''].join('|');

  const memoised = valuationMemo.get(memoKey);
  if (memoised && Date.now() - memoised.at < VALUATION_MEMO_TTL_MS) {
    return memoised.value;
  }

  const response = await fetch(`${serverApiUrl()}/tools/valuation`, {
    method: 'POST',
    signal: AbortSignal.timeout(30_000),
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(key ? { 'X-API-Key': key } : {}),
    },
    body: JSON.stringify({
      city,
      street: street || undefined,
      area_sqm: subject.area_sqm ?? undefined,
      rooms: subject.rooms ?? undefined,
    }),
    // The register is a moving target, but a page that is asked for again
    // a minute later does not need a different answer.
    cache: 'no-store',
  });
  // 422: the address of the page names an area or rooms no home has, and nothing is comparable to that.
  const nothingToCompare = response.status === 404 || response.status === 422;
  if (!response.ok && !nothingToCompare) {
    throw new Error(`The valuation answered ${response.status}`);
  }
  const data = nothingToCompare ? null : ((await response.json()) as ValuationResponse);
  const value = data && typeof data === 'object' ? data : null;

  valuationMemo.set(memoKey, { at: Date.now(), value });
  // The memo is bounded: a public site can be asked about any address, and
  // an unbounded map is a leak with a long tail.
  if (valuationMemo.size > VALUATION_MEMO_MAX) {
    const oldest = [...valuationMemo.entries()].sort(
      (left, right) => left[1].at - right[1].at,
    );
    for (const [key] of oldest.slice(0, oldest.length - VALUATION_MEMO_MAX + 1)) {
      valuationMemo.delete(key);
    }
  }
  return value;
}

/**
 * The places the site knows, read on the server.
 *
 * The place pages are read on the server for the same reason the property
 * page is: a crawler that does not run the JavaScript has to receive the
 * numbers, not an empty shell.
 *
 * Right after a start the register is counted first, which takes seconds. A page
 * that can do without the list says how long it waits.
 */
export async function fetchServerPlaceCatalogue(
  budgetMs?: number,
): Promise<PlaceCatalogue | null> {
  return budgetMs === undefined ? readPlaceCatalogue() : within(budgetMs, readPlaceCatalogue());
}

async function readPlaceCatalogue(): Promise<PlaceCatalogue | null> {
  try {
    const response = await fetch(`${serverApiUrl()}/places`, {
      headers: readHeaders(),
      next: { revalidate: 3600 },
      signal: AbortSignal.timeout(10_000),
    });
    if (!response.ok) return null;
    const data = (await response.json()) as PlaceCatalogue;
    return data && typeof data === 'object' ? data : null;
  } catch {
    return null;
  }
}

/**
 * What the register holds for a place, read on the server.
 *
 * `district` narrows the answer to one district of the city - the register
 * knows streets, so the district's figures are the figures of the sales
 * registered on the streets that district stands on.
 *
 * Returns `null` when the register holds nothing for that place: the
 * endpoint answers 404 for a place it does not cover, and that is a page
 * that does not exist.
 *
 * A register that did not answer throws instead. The page is then a 500,
 * which a search engine reads as "come back later"; as a 404 one outage would
 * tell it to drop every price page of the site.
 */
export async function fetchServerPlaceFigures(
  citySlug: string,
  districtSlug?: string,
): Promise<PlaceFigures | null> {
  if (!citySlug) return null;
  const path = districtSlug
    ? `/places/${encodeURIComponent(citySlug)}/${encodeURIComponent(districtSlug)}`
    : `/places/${encodeURIComponent(citySlug)}`;
  const response = await fetch(`${serverApiUrl()}${path}`, {
    headers: readHeaders(),
    // The register moves, but a page that is asked for again a minute
    // later does not need a different answer.
    next: { revalidate: 3600 },
    signal: AbortSignal.timeout(10_000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`The register answered ${response.status}`);
  const data = (await response.json()) as PlaceFigures;
  return data && typeof data === 'object' ? data : null;
}

/**
 * The fewest sales a city is compared on. The register covers some cities with
 * a sale or two; a median of two deeds from three years ago is true, and next
 * to a median of seven thousand it misleads. Such a city keeps its own page,
 * where its sample is the first thing said.
 */
export const MIN_COMPARED_SALES = 30;

/** How many cities the price tables read: the register covers a handful. */
const MAX_PRICED_PLACES = 12;

/**
 * What a square metre costs in every city the register covers, dearest first.
 *
 * A cold city takes the register seconds to measure, and a page does not wait
 * seconds for a table: past the budget the answer is `null` and the page is
 * served without it. The reading goes on and fills the cache, which then
 * answers at once - and refreshes itself behind the reader - for every later
 * visitor.
 *
 * There is one reading at a time, city after city, however many pages ask for
 * it. Right after a deploy every page used to start its own dozen, and the
 * database of a small server answered none of them and refused every write.
 */
let officialPricesInFlight: Promise<PlaceFigures[] | null> | null = null;

async function readOfficialPrices(): Promise<PlaceFigures[] | null> {
  const catalogue = await fetchServerPlaceCatalogue();
  const priced: PlaceFigures[] = [];
  for (const place of (catalogue?.places ?? []).slice(0, MAX_PRICED_PLACES)) {
    const entry = await fetchServerPlaceFigures(place.slug).catch(() => null);
    if (
      typeof entry?.median_price_per_sqm === 'number' &&
      entry.sample_size >= MIN_COMPARED_SALES
    ) {
      priced.push(entry);
    }
  }
  priced.sort((a, b) => (b.median_price_per_sqm ?? 0) - (a.median_price_per_sqm ?? 0));
  return priced.length ? priced : null;
}

export async function fetchServerOfficialPrices(budgetMs = 2500): Promise<PlaceFigures[] | null> {
  officialPricesInFlight ??= readOfficialPrices().finally(() => {
    officialPricesInFlight = null;
  });
  return within(budgetMs, officialPricesInFlight);
}

/** The answer when it comes in time, and `null` when not. The reading goes on either way. */
async function within<T>(budgetMs: number, reading: Promise<T>): Promise<T | null> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const budget = new Promise<null>((resolve) => {
    timer = setTimeout(() => resolve(null), budgetMs);
  });
  try {
    return await Promise.race([reading, budget]);
  } finally {
    clearTimeout(timer);
  }
}
