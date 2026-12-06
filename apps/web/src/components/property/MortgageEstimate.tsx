'use client';

import React from 'react';
import { useTranslations } from 'next-intl';

import { MORTGAGE_DEFAULTS, formatMonthlyPayment } from '@/lib/mortgage';
import { isRentalListing, priceCurrency } from '@/lib/format';
import { cn } from '@/lib/utils';

interface MortgageEstimateProps {
  /** Listing price. Component hides itself if invalid. */
  price?: number | null;
  /** The listing's currency; the deployment's when the listing has none. */
  currency?: string | null;
  /**
   * The listing's kind. A rent is not bought, so a rental gets no mortgage
   * estimate at all.
   */
  listingType?: string | null;
  /** Locale used by Intl.NumberFormat. */
  locale?: string;
  /** Annual interest rate percent - stated on the screen, never only in a tooltip. */
  interestRate?: number;
  /** Down payment percent (default 20). */
  downPaymentPercent?: number;
  /** Loan term in years (default 30). */
  loanYears?: number;
  /** Optional className for layout tweaks. */
  className?: string;
}

/**
 * The monthly payment a purchase price implies, with its assumptions.
 *
 * Pure client-side math - no network call - so the rate, the down payment
 * and the term it rests on are written beside the figure: a reader sees what
 * the number assumes, not only the number. Renders nothing for a rental or a
 * missing price.
 */
export function MortgageEstimate({
  price,
  currency,
  listingType,
  locale = 'en-US',
  interestRate = MORTGAGE_DEFAULTS.interestRate,
  downPaymentPercent = MORTGAGE_DEFAULTS.downPaymentPercent,
  loanYears = MORTGAGE_DEFAULTS.loanYears,
  className,
}: MortgageEstimateProps) {
  const t = useTranslations('property');
  const rental = isRentalListing({ listing_type: listingType });
  const estimate = rental
    ? null
    : formatMonthlyPayment(price, {
        currency: priceCurrency(currency),
        locale,
        interestRate,
        downPaymentPercent,
        loanYears,
      });
  if (!estimate) return null;

  const assumptions = t('estimate.assumptions', {
    down: downPaymentPercent,
    years: loanYears,
    rate: interestRate,
  });

  return (
    <div
      data-testid="mortgage-estimate"
      className={cn('flex flex-col gap-0.5 text-annot text-muted-foreground', className)}
      aria-label={`${t('estimateLabel', { value: estimate.display })} - ${assumptions}`}
    >
      <span className="flex items-baseline gap-1.5">
        <span className="font-mono font-medium tabular-nums text-foreground">
          {estimate.display}
        </span>
        <span>{t('estimate.abbr')}</span>
      </span>
      <span>{assumptions}</span>
    </div>
  );
}

export default MortgageEstimate;
