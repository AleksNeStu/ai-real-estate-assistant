'use client';

import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';

import { HeartButton } from '@/components/property';
import { ListingKindTag } from '@/components/search/listing-kind-tag';
import { EmptyState } from '@/components/ui/states';
import { formatPrice, isRentalListing, priceCurrency, resolveLocale } from '@/lib/format';
import { formatMonthlyPayment } from '@/lib/mortgage';
import type { SearchResultItem } from '@/lib/types';

/**
 * The results as a ledger of prices.
 *
 * A list of listings is a list, not a set of objects: the design draws it as
 * rows under a rule, the price in mono on the right and the listing on the
 * left. The card that used to draw them is still the card of the drawer, the
 * map popup and the listing generator - this row is the list.
 *
 * Every row keeps `data-testid="property-card"`: the end-to-end suite counts
 * the listings through it, and the meaning of the handle - "one rendered
 * listing" - did not change.
 */

export interface ResultsLedgerProps {
  results: SearchResultItem[];
  /** The sentence the results answered (kept for the callers; the rows no longer vote on it). */
  query?: string;
  className?: string;
  /** The listing the map is pointing at; its row carries the selected rule. */
  highlightedId?: string | null;
  /** The row under the pointer or the focus, `null` when it leaves. */
  onHighlight?: (id: string | null) => void;
}

export function ResultsLedger({
  results,
  className,
  highlightedId = null,
  onHighlight,
}: ResultsLedgerProps) {
  const t = useTranslations('property.card');
  const tSearch = useTranslations('search');
  const tLanding = useTranslations('landing.hero');
  const tProperty = useTranslations('property');
  const locale = useLocale();

  // A list that knows how to say it is empty. The route hands the whole
  // result set over, so the case of nothing to show is handled here.
  if (results.length === 0) {
    return (
      <div className={className}>
        <EmptyState
          className="px-6"
          title={tSearch('results.noResults')}
          description={tSearch('results.noResultsHint')}
        />
      </div>
    );
  }

  return (
    <div className={className}>
      {results.map((item, index) => {
        const property = item.property;
        const currency = priceCurrency(property.currency);
        const isRent = isRentalListing(property);
        const amount = formatPrice(property.price, currency, locale);
        // A rent is a monthly figure, and the row says so.
        const price = amount && isRent ? t('perMonth', { price: amount }) : amount;
        const title = property.title || t('untitled');
        // The address already names the district, the city and the country,
        // so it is written once and nothing is appended to it.
        const location =
          property.address ||
          [property.city, property.country].filter(Boolean).join(', ') ||
          t('locationUnavailable');

        const facts = [
          property.rooms ? t('beds', { count: property.rooms }) : null,
          property.area_sqm ? `${property.area_sqm} ${t('areaUnit')}` : null,
        ].filter(Boolean);

        // A price per m² is a sale figure: a monthly rent divided by the
        // area is a different quantity, and it never stands next to one.
        const perSqm =
          !isRent && property.price && property.area_sqm
            ? tLanding('instrumentPerSqm', {
                amount: Math.round(property.price / property.area_sqm).toLocaleString(
                  resolveLocale(locale)
                ),
                currency,
              })
            : null;

        const details = [...facts, perSqm].filter(Boolean);

        // A rented flat is priced per month already; a sold one is priced
        // once, and the estimate says what that price costs per month.
        const monthly =
          !isRent && property.price
            ? formatMonthlyPayment(property.price, {
                currency,
                locale: resolveLocale(locale),
                interestRate: 6.5,
                downPaymentPercent: 20,
                loanYears: 30,
              })
            : null;
        const monthlyLabel = monthly
          ? tLanding('instrumentPerMonth', {
              amount: formatPrice(Math.round(monthly.raw), currency, locale),
            })
          : null;

        const photo = property.images?.[0];
        const highlighted = Boolean(property.id) && property.id === highlightedId;

        return (
          <article
            key={`${property.id ?? 'unknown'}-${index}`}
            data-testid="property-card"
            aria-label={title}
            data-active={highlighted ? 'true' : undefined}
            onMouseEnter={onHighlight ? () => onHighlight(property.id ?? null) : undefined}
            onMouseLeave={onHighlight ? () => onHighlight(null) : undefined}
            onFocus={onHighlight ? () => onHighlight(property.id ?? null) : undefined}
            onBlur={onHighlight ? () => onHighlight(null) : undefined}
            className={[
              'grid grid-cols-[minmax(0,1fr)] gap-y-2 border-b border-border px-6 py-4 transition-colors',
              highlighted ? 'bg-muted/60 shadow-rule-left' : '',
              photo ? 'md:grid-cols-[128px_minmax(0,1fr)] md:gap-x-4' : '',
            ].join(' ')}
          >
            {/* The photo slot is drawn only for a listing that has a photo:
                a grey box that says "Property image" is not information. */}
            {photo ? (
              <div className="relative hidden h-24 w-full self-start overflow-hidden rounded-md border border-border bg-muted md:block">
                <img src={photo} alt="" loading="lazy" className="size-full object-cover" />
              </div>
            ) : null}

            <div className="min-w-0">
              <div className="flex items-baseline justify-between gap-2">
                <span className="flex min-w-0 items-baseline gap-2">
                  <span className="font-mono text-body font-semibold leading-5 text-foreground">
                    {price || t('priceOnRequest')}
                  </span>
                  <ListingKindTag listing={property} />
                </span>
                {monthlyLabel ? (
                  <span
                    className="font-mono text-annot leading-4 text-success"
                    title={tProperty('estimateTitle', { down: 20, years: 30, rate: 6.5 })}
                  >
                    {monthlyLabel}
                  </span>
                ) : null}
              </div>
              {property.id ? (
                <Link
                  href={`/${locale}/property/${property.id}`}
                  className="mt-1 block truncate text-body font-medium leading-5 text-foreground underline-offset-4 hover:underline"
                >
                  {title}
                </Link>
              ) : (
                <p className="mt-1 truncate text-body font-medium leading-5 text-foreground">
                  {title}
                </p>
              )}
              <p className="mt-1 truncate text-annot leading-4 text-muted-foreground">{location}</p>
              {details.length ? (
                <p className="mt-1 text-annot leading-4 text-muted-foreground">
                  {details.join(' • ')}
                </p>
              ) : null}
            </div>

            {/* The buyer's list keeps one control per row: saving it. The
                listing generator and the relevance vote are tools of the
                agent and of the evaluation, not of the buyer reading a list. */}
            {property.id ? (
              <div className="flex items-center gap-2 md:col-span-full">
                <HeartButton propertyId={property.id} size="sm" />
              </div>
            ) : null}
          </article>
        );
      })}
    </div>
  );
}
