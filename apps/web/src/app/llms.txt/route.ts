import { extensions } from '@/extensions';
import { serverApiUrl } from '@/lib/api/server';
import { defaultLocale } from '@/i18n/config';
import { hasPage, isListed, ownPageAt } from '@/lib/distribution';
import { LLMS_TXT_BASE } from '@/lib/llms-txt';
import { LOCALES } from '@/lib/metadata';
import { absoluteUrl } from '@/lib/site';

/**
 * The llms.txt route.
 *
 * WHY A ROUTE AND NOT A FILE
 *
 * The document used to be a static file in `public/`. A static file can only
 * say what the author knew when it was written. An answer engine that asks
 * "what does this deployment actually hold?" needs the two facts that change
 * with the instance: the routes that are live, and the catalogue. Both are
 * read here, at request time, from the running deployment.
 *
 * The hand-written half stays in `@/lib/llms-txt` - what the product IS, what
 * it is for, what it is not for. This route adds what the instance IS.
 */

/** The public routes, in the order a reader should meet them. */
const ROUTES = [
  ['/', 'The landing page: what the product is, and the way into it.'],
  ['/search', 'Natural-language property search - the main way in.'],
  ['/chat', 'The assistant: multi-turn questions about properties and markets.'],
  ['/city-overview', 'Listing counts and prices for the cities of the catalogue.'],
  ['/market-trends', 'Price history, listing volume and market indicators per city.'],
  ['/valuation', 'What a square metre costs in every Polish town and county with enough registered notarial sales, each on a page of its own, and an estimate for one address.'],
  ['/tools', 'The financial calculators: mortgage, rent-vs-buy, ROI, TCO.'],
  ['/agents', 'The agent directory of the deployment.'],
  ['/knowledge', 'The knowledge base: documents and the questions asked of them.'],
  ['/showcase', 'What the assistant can do, end to end, with real forks.'],
  ['/metrics', "The project's own numbers: the providers, the deployment targets, the community's - with the day each was measured."],
] as const;

/**
 * The catalogue of this deployment: how many listings it holds, in which
 * cities, and a few of them by name.
 */
/**
 * The size of the catalogue, from the catalogue's own statistics.
 *
 * A page of five listings is not the size of a catalogue: the number
 * the document states has to be the number the deployment holds.
 */
async function catalogueStats(): Promise<
  { total: number; cities: { name: string; count: number }[] } | null
> {
  try {
    const response = await fetch(`${serverApiUrl()}/catalogue/stats`, {
      headers: { Accept: 'application/json' },
      next: { revalidate: 3600 },
      signal: AbortSignal.timeout(10_000),
    });
    if (!response.ok) return null;
    const data = (await response.json()) as {
      total?: number;
      cities?: { name: string; count: number }[];
    };
    return {
      total: typeof data.total === 'number' ? data.total : 0,
      cities: Array.isArray(data.cities) ? data.cities : [],
    };
  } catch {
    return null;
  }
}

async function catalogueSection(): Promise<string> {
  const empty = [
    '## The catalogue of this deployment',
    '',
    'The catalogue could not be read when this document was served. The API is',
    'at `/api/v1/properties`.',
    '',
  ].join('\n');

  try {
    const response = await fetch(`${serverApiUrl()}/properties?limit=5`, {
      headers: { Accept: 'application/json' },
      next: { revalidate: 3600 },
      signal: AbortSignal.timeout(10_000),
    });
    if (!response.ok) return empty;

    const data = (await response.json()) as {
      properties?: {
        id?: string;
        title?: string;
        city?: string;
        price?: number;
        currency?: string;
        rooms?: number;
      }[];
      has_more?: boolean;
    };
    const properties = data?.properties ?? [];
    if (!properties.length) return empty;

    const stats = await catalogueStats();
    const total = stats?.total ?? properties.length;
    const cities = stats?.cities ?? [];
    const cityLine = cities.length
      ? ` in ${cities.map((city) => `${city.name} (${city.count})`).join(', ')}`
      : '';
    const lines = properties.map((property) => {
      const where = property.city ?? '';
      const price =
        typeof property.price === 'number'
          ? ` — ${property.price.toLocaleString('en-US')} ${property.currency ?? ''}`
          : '';
      const rooms = property.rooms ? `, ${property.rooms} rooms` : '';
      return `- [${property.title ?? property.id}](${absoluteUrl(`/${defaultLocale}/property/${property.id}`)}) — ${where}${rooms}${price}`;
    });

    return [
      '## The catalogue of this deployment',
      '',
      `This deployment holds ${total} listings${cityLine}. A few of them:`,
      '',
      ...lines,
      '',
      `The whole catalogue: ${absoluteUrl(`/${defaultLocale}/search`)}.`,
      '',
    ].join('\n');
  } catch {
    return empty;
  }
}

export const dynamic = 'force-dynamic';

export async function GET(): Promise<Response> {
  // What a distribution shows at an address of ours, it describes in its own half.
  const ours = (path: string) => hasPage(path) && isListed(path) && !ownPageAt(path);
  const routes = ROUTES.filter(([path]) => ours(path)).map(([path, description]) => {
    const line = path === '/' ? '- [The landing page](/)' : `- [${path}](${absoluteUrl(`/${defaultLocale}${path}`)})`;
    return `${line}: ${description}`;
  });

  const languages = LOCALES.map((locale) => `- ${locale}: ${absoluteUrl(`/${locale}`)}`).join('\n');

  const body = [
    (extensions.site?.llms ?? LLMS_TXT_BASE).trimEnd(),
    '',
    ...(routes.length ? ['## The live routes of this deployment', '', ...routes, ''] : []),
    '## The languages',
    '',
    languages,
    '',
    ...(hasPage('/search') && isListed('/property') ? [await catalogueSection()] : []),
  ].join('\n');

  return new Response(body, {
    headers: {
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'public, max-age=3600, stale-while-revalidate=86400',
    },
  });
}
