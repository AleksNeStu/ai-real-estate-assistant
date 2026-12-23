'use client';

import { useLocale, useTranslations } from 'next-intl';

import { formatPrice, isRentalListing, priceCurrency, resolveLocale } from '@/lib/format';
import type { PropertyFacts } from '@/lib/types';

const AMENITIES = [
  'has_balcony',
  'has_garden',
  'has_elevator',
  'has_parking',
  'has_garage',
  'is_furnished',
] as const;

/** A property in the words of the reader: what it costs, where it is, what it has. */
export function useListingWords() {
  const t = useTranslations('shortlist');
  const tCard = useTranslations('property.card');
  const locale = useLocale();
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 1 });

  return {
    title: (listing: PropertyFacts) => listing.title || listing.city || tCard('untitled'),
    price: (listing: PropertyFacts) => {
      if (!listing.price) return tCard('priceOnRequest');
      const amount = formatPrice(listing.price, priceCurrency(listing.currency), locale);
      return isRentalListing(listing) ? tCard('perMonth', { price: amount }) : amount;
    },
    place: (listing: PropertyFacts & { address?: string | null }) =>
      [listing.address, listing.district, listing.city].filter(Boolean).join(', '),
    facts: (listing: PropertyFacts) =>
      [
        listing.rooms ? t('rooms', { count: listing.rooms }) : null,
        listing.area_sqm ? `${number.format(listing.area_sqm)} ${tCard('areaUnit')}` : null,
        typeof listing.floor === 'number'
          ? listing.floor === 0
            ? t('groundFloor')
            : t('floor', { floor: listing.floor })
          : null,
        listing.year_built ? t('builtIn', { year: String(listing.year_built) }) : null,
        ...AMENITIES.filter((name) => listing[name]).map((name) => t(`amenities.${name}`)),
      ]
        .filter((fact): fact is string => Boolean(fact))
        // A line breaks between two facts, not between "3" and "rooms".
        .map((fact) => fact.replaceAll(' ', '\u00a0'))
        .join(' · '),
  };
}
