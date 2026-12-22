import { setRequestLocale } from 'next-intl/server';

import { fetchServerCatalogueStats } from '@/lib/api/server';

import CityOverviewView from './city-overview-view';

/** The catalogue changes with the deployment, so the page is read per request. */
export const dynamic = 'force-dynamic';

/** The city overview arrives with its table filled in; the map joins in the browser. */
export default async function CityOverviewPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  setRequestLocale((await params).locale);
  return <CityOverviewView initialStats={await fetchServerCatalogueStats()} />;
}
