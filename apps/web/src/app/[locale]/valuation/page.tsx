import { setRequestLocale } from 'next-intl/server';

import { OfficialPrices } from '@/components/valuation/official-prices';

import ValuationView from './valuation-view';

/** The register moves and the form reads the address, so the page is read per request. */
export const dynamic = 'force-dynamic';

/**
 * The valuation: the form, and under it what the official register says a
 * square metre costs in every city it covers. The second half is the answer
 * most readers come for, and it needs no form and no script.
 */
export default async function ValuationPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <>
      <ValuationView />
      <OfficialPrices locale={locale} />
    </>
  );
}
