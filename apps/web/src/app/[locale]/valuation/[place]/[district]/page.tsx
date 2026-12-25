import type { Metadata } from 'next';

import { placeMetadata, PlaceRoute } from '@/components/valuation/place-page';

interface DistrictRouteProps {
  params: Promise<{ locale: string; place: string; district: string }>;
}

/**
 * One district of a city, as the register holds it.
 *
 * The register knows streets, not districts: the figures of a district are
 * the figures of the sales registered on the streets that district stands
 * on.
 */
export async function generateMetadata({ params }: DistrictRouteProps): Promise<Metadata> {
  const { locale, place, district } = await params;
  return placeMetadata(locale, place, district);
}

export default async function DistrictRoute({ params }: DistrictRouteProps) {
  const { locale, place, district } = await params;
  return <PlaceRoute locale={locale} place={place} district={district} />;
}
