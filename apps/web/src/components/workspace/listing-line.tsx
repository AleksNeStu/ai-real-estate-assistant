'use client';

import { useLocale, useTranslations } from 'next-intl';

import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { photoAddress } from '@/lib/api';
import { formatPrice, isRentalListing, priceCurrency, resolveLocale } from '@/lib/format';
import type { AgentProperty, PropertyFacts } from '@/lib/types';

export const AMENITIES = [
  'has_balcony',
  'has_garden',
  'has_elevator',
  'has_parking',
  'has_garage',
  'is_furnished',
] as const;

const DAY = 24 * 60 * 60 * 1000;
/** After a month nobody can say from memory that a listing is still as it was. */
const STALE_AFTER = 30;

/** How many days ago the agent last checked the listing, once it is long ago. */
export function staleDays(confirmedOn?: string | null): number | null {
  if (!confirmedOn) return null;
  const days = Math.floor((Date.now() - Date.parse(confirmedOn)) / DAY);
  return days >= STALE_AFTER ? days : null;
}

/** A property in the words of the reader: what it costs, where it is, what it has. */
export function useListingWords() {
  const t = useTranslations('shortlist');
  const tCard = useTranslations('property.card');
  const locale = useLocale();
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 1 });
  const money = (amount: number, listing: PropertyFacts) =>
    formatPrice(amount, priceCurrency(listing.currency), locale);

  return {
    money,
    title: (listing: PropertyFacts) => listing.title || listing.city || tCard('untitled'),
    price: (listing: PropertyFacts) => {
      if (!listing.price) return tCard('priceOnRequest');
      const amount = money(listing.price, listing);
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
        listing.monthly_costs
          ? t('monthlyCosts', { amount: money(listing.monthly_costs, listing) })
          : null,
        listing.energy_rating ? t('energyClass', { letter: listing.energy_rating }) : null,
      ]
        .filter((fact): fact is string => Boolean(fact))
        // A line breaks between two facts, not between "3" and "rooms".
        .map((fact) => fact.replaceAll(' ', '\u00a0'))
        .join(' · '),
    confirmed: (listing: PropertyFacts) =>
      listing.confirmed_on
        ? t('confirmed', {
            date: new Date(listing.confirmed_on).toLocaleDateString(resolveLocale(locale), {
              // The day is a day, not a moment somewhere.
              timeZone: 'UTC',
            }),
          })
        : null,
  };
}

/** A picture of a listing. It asks for itself with the session of the reader. */
export function Picture({
  src,
  alt,
  width,
  height,
  className,
}: {
  src: string;
  alt: string;
  width: number;
  height: number;
  className?: string;
}) {
  return (
    // The image service of the framework fetches without the session, and gets nothing.
    <img
      src={src}
      alt={alt}
      width={width}
      height={height}
      loading="lazy"
      decoding="async"
      className={className}
    />
  );
}

/** One listing in a list of an agent: its cover, what it costs, where it is, what it has. */
export function ListingBrief({
  listing,
  name,
  annotation,
}: {
  listing: AgentProperty;
  /** The title, when it is more than a text. */
  name?: React.ReactNode;
  /** The small line under it. Without one, the agent's own number. */
  annotation?: string;
}) {
  const t = useTranslations('workspace.listings');
  const words = useListingWords();
  const [cover] = listing.photos;
  const stale = staleDays(listing.confirmed_on);
  const note = annotation ?? listing.reference;

  return (
    <div className="flex min-w-0 items-start gap-3">
      {cover ? (
        <Picture
          src={photoAddress(listing.id, cover.id)}
          alt=""
          width={96}
          height={72}
          className="hidden h-18 w-24 shrink-0 rounded-md bg-muted object-cover sm:block"
        />
      ) : null}
      <div className="flex min-w-0 flex-col gap-0.5">
        <span className="break-words text-app font-medium text-foreground">
          {name ?? words.title(listing)}
        </span>
        <span className="font-mono text-app text-foreground">{words.price(listing)}</span>
        <span className="break-words text-label text-muted-foreground">
          {[
            words.place(listing),
            words.facts(listing),
            cover ? t('photos', { count: listing.photos.length }) : null,
          ]
            .filter(Boolean)
            .join(' · ')}
        </span>
        {stale ? (
          <span className="text-label text-warning">{t('stale', { days: stale })}</span>
        ) : null}
        {note ? <MonoAnnotation className="break-words">{note}</MonoAnnotation> : null}
      </div>
    </div>
  );
}
