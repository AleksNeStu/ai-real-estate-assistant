import { Suspense } from 'react';
import { redirect } from 'next/navigation';
import { setRequestLocale } from 'next-intl/server';

import { OfficialPrices } from '@/components/valuation/official-prices';
import { PlaceDirectory } from '@/components/valuation/place-links';
import { withSlot } from '@/lib/utm';
import { encodeValuationSlug, subjectOfForm, valuationPath } from '@/lib/valuation-slug';

import ValuationView from './valuation-view';

/** The register moves and the form reads the address, so the page is read per request. */
export const dynamic = 'force-dynamic';

/**
 * The valuation: the form, and under it what the official register says a
 * square metre costs in the big cities, and the way to every other place. That is the answer
 * most readers come for, and it needs no form and no script.
 *
 * The landing asks for an address with a plain form that opens this page. An
 * address has a page of its own, so the visitor is sent there.
 */
export default async function ValuationPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);

  const { city, street, area, from } = await searchParams;
  const subject = subjectOfForm({ city, street, area });
  if (subject) {
    const answer = valuationPath(locale, encodeValuationSlug(subject));
    redirect(typeof from === 'string' ? withSlot(answer, from) : answer);
  }

  return (
    <>
      <ValuationView />
      <OfficialPrices locale={locale} />
      <Suspense fallback={null}>
        <PlaceDirectory locale={locale} />
      </Suspense>
    </>
  );
}
