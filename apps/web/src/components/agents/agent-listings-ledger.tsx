'use client';

import { useLocale, useTranslations } from 'next-intl';

import { formatPrice, isRentalListing, priceCurrency, resolveLocale } from '@/lib/format';
import { ListingKindTag } from '@/components/search/listing-kind-tag';
import type { AgentListing } from '@/lib/types';
import { Button } from '@/components/ui/button';

/**
 * The listings of an agent, as a ledger.
 *
 * The prototype draws them as rows: the picture on the left, the price in
 * mono, the listing and its street, the price per m² in mono, and the way
 * to book a viewing at the end of the row. A row is a listing, so the row
 * carries `data-testid="property-card"` - the handle means the same thing
 * it means on the search route: one rendered listing.
 *
 * The selected row is the one the contact form is about, so the page and
 * this ledger share the selection.
 */

export interface AgentListingsLedgerProps {
  listings: AgentListing[];
  /** The listing the contact form is about. */
  selectedPropertyId: string | null;
  /** Called when a row is picked. */
  onSelect: (propertyId: string) => void;
  /** Called when the reader asks for a viewing of a row. */
  onSchedule: (propertyId: string) => void;
  className?: string;
}

export function AgentListingsLedger({
  listings,
  selectedPropertyId,
  onSelect,
  onSchedule,
  className,
}: AgentListingsLedgerProps) {
  const t = useTranslations('agents');
  const tCard = useTranslations('property.card');
  const locale = useLocale();

  return (
    <div className={className}>
      {listings.map((listing) => {
        const property = listing.property;
        const selected = listing.property_id === selectedPropertyId;
        const currency = priceCurrency(property?.currency);
        const isRent = isRentalListing(property);
        const amount = formatPrice(property?.price, currency, locale);
        const price = amount && isRent ? tCard('perMonth', { price: amount }) : amount;
        const title = property?.title || tCard('untitled');
        const location =
          property?.address ||
          [property?.city, property?.country].filter(Boolean).join(', ') ||
          tCard('locationUnavailable');
        // A price per m² is a sale figure only.
        const perSqm =
          !isRent && property?.price && property?.area_sqm
            ? Math.round(property.price / property.area_sqm).toLocaleString(resolveLocale(locale))
            : null;

        return (
          <div
            key={listing.id}
            data-testid="property-card"
            role="article"
            aria-label={title}
            className={[
              'grid grid-cols-[72px_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2',
              'border-b border-border py-2.5 transition-colors',
              'md:grid-cols-[100px_minmax(0,1fr)_minmax(0,1.6fr)_96px_150px]',
              selected ? 'bg-muted' : 'hover:bg-muted/60',
            ].join(' ')}
          >
            {/* The column keeps the rows aligned; a row without a photo leaves
                it blank instead of drawing an empty grey tile. */}
            <span
              aria-hidden="true"
              className={
                property?.images?.[0]
                  ? 'h-14 w-full overflow-hidden rounded-md border border-border bg-muted'
                  : 'h-14 w-full'
              }
            >
              {property?.images?.[0] ? (
                <img
                  src={property.images[0]}
                  alt=""
                  loading="lazy"
                  className="size-full object-cover"
                />
              ) : null}
            </span>

            <span className="flex flex-col items-start gap-0.5">
              <span className="font-mono text-body font-semibold text-foreground">
                {price || tCard('priceOnRequest')}
              </span>
              {property ? <ListingKindTag listing={property} /> : null}
            </span>

            <span className="col-span-2 flex min-w-0 flex-col md:col-span-1">
              {/* The title is the row's control: a reader picks the listing
                  they want to ask about with the title, with the keyboard as
                  well as with the mouse. */}
              <button
                type="button"
                onClick={() => onSelect(listing.property_id)}
                className="truncate text-left text-app font-medium text-foreground hover:underline focus-visible:outline-none focus-visible:outline-2 focus-visible:outline-ring/50"
              >
                {title}
              </button>
              <span className="truncate text-annot text-muted-foreground">{location}</span>
            </span>

            <span className="hidden font-mono text-annot text-muted-foreground md:block">
              {perSqm ? `${perSqm} ${currency}/m²` : '—'}
            </span>

            <span className="col-span-2 flex justify-end md:col-span-1">
              <Button
                variant="outline"
                size="sm"
                onClick={(event) => {
                  event.stopPropagation();
                  onSelect(listing.property_id);
                  onSchedule(listing.property_id);
                }}
                className="h-8 text-label"
              >
                {t('scheduleViewing')}
              </Button>
            </span>
          </div>
        );
      })}
    </div>
  );
}
