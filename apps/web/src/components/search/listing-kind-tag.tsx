'use client';

import { useTranslations } from 'next-intl';

import { isRentalListing } from '@/lib/format';
import { cn } from '@/lib/utils';

/**
 * The small tag that says whether a price is a rent or a sale.
 *
 * A rent of 4 100 zł and a sale of 410 000 zł are different quantities, and
 * a row that prints only the number leaves the reader to guess which one it
 * is. The tag is chrome, not an action: muted ink on a hairline, never teal.
 */
export function ListingKindTag({
  listing,
  className,
}: {
  listing?: { listing_type?: string | null } | null;
  className?: string;
}) {
  const t = useTranslations('property.card');
  const rent = isRentalListing(listing);
  return (
    <span
      data-testid="listing-kind-tag"
      className={cn(
        'inline-flex items-center rounded-sm border border-border px-1 text-annot leading-4 text-muted-foreground',
        className
      )}
    >
      {rent ? t('rentTag') : t('saleTag')}
    </span>
  );
}
