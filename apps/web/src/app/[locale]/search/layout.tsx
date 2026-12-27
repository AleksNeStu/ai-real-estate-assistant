import type { Metadata } from 'next';
import type { ReactNode } from 'react';

import { getTranslations } from 'next-intl/server';

import { PAGE_SECTION } from '@/components/ui/page-shell';
import { PlaceLinks } from '@/components/valuation/place-links';
import { fetchServerPlaceCatalogue } from '@/lib/api/server';
import { routeMetadata } from '@/lib/metadata';

/**
 * The metadata of /<locale>/search.
 *
 * The page itself is a client component, so it cannot export metadata - this
 * server layout is where the route declares what it is. Without it every
 * public route inherited the layout's title and description, and fourteen
 * routes claimed to be the same page.
 */
export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  return routeMetadata(locale, '/search', 'search', 'pages');
}

/**
 * The search reads its question from the address, so it is rendered per
 * request. Prerendered, everything that reads the address waits for the
 * browser, and the page arrives as an empty frame.
 */
export const dynamic = 'force-dynamic';

/** How long the search waits for the cities before it goes out without them. */
const BUDGET_MS = 1500;

/**
 * The search, and under it the prices of the big cities.
 *
 * Before the first question the search holds nothing, and a reader who runs no script never
 * asks one. The links are what the page can say without it.
 */
export default async function SearchLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const places = (await fetchServerPlaceCatalogue(BUDGET_MS))?.places ?? [];
  const cities = places.filter((place) => place.districts.length);
  if (!cities.length) return children;

  const t = await getTranslations({ locale, namespace: 'pages.search' });
  return (
    <>
      {children}
      <nav aria-labelledby="search-places" className={PAGE_SECTION} data-testid="search-places">
        <h2 id="search-places" className="mb-3 mt-0 text-app font-semibold">
          {t('places')}
        </h2>
        <PlaceLinks
          links={cities.map(({ name, slug }) => ({ name, href: `/${locale}/valuation/${slug}` }))}
        />
      </nav>
    </>
  );
}
