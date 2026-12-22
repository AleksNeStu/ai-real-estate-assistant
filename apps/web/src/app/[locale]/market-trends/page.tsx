import { setRequestLocale } from 'next-intl/server';

import { fetchServerMarket } from '@/lib/api/server';

import MarketTrendsView from './market-trends-view';

/** The catalogue changes with the deployment, so the page is read per request. */
export const dynamic = 'force-dynamic';

export default async function MarketTrendsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  setRequestLocale((await params).locale);
  const { trends, indicators } = await fetchServerMarket();
  return <MarketTrendsView initialTrends={trends} initialIndicators={indicators} />;
}
