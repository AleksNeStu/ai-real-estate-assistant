'use client';

import { useLocale, useTranslations } from 'next-intl';

import { Card } from '@/components/ui/card';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { formatPrice } from '@/lib/format';
import type { MarketIndicators } from '@/lib/types';

import { MissingValue } from './market-indicators';

/**
 * The districts that moved.
 *
 * Two lists side by side - the dearest and the cheapest - and each one is a
 * ledger: the district on the left, how much it asks on the right, and how
 * many listings stand behind that number underneath.
 */

interface District {
  name: string;
  /** Null when the district has too few listings for a median. */
  median_price: number | null;
  count: number | null;
}

export interface DistrictsLedgerProps {
  indicators: MarketIndicators;
  /**
   * The currency the listings of this market are priced in.
   *
   * The indicators API does not carry one, so the price is written as a bare
   * number when it is unknown: a dollar sign in front of a Polish listing
   * would be a guess.
   */
  currency?: string;
  /** The market is rents: every median is a monthly figure and reads "/mo". */
  perMonth?: boolean;
  className?: string;
}

export function DistrictsLedger({
  indicators,
  currency,
  perMonth = false,
  className,
}: DistrictsLedgerProps) {
  const t = useTranslations('pages.marketTrends');
  const tCard = useTranslations('property.card');
  const tCma = useTranslations('cma.preview');
  const locale = useLocale();

  const hottest = indicators.hottest_districts ?? [];
  const coldest = indicators.coldest_districts ?? [];

  if (hottest.length === 0 && coldest.length === 0) return null;

  const monthly = (price: string): string => (perMonth ? tCard('perMonth', { price }) : price);

  const renderList = (
    title: string,
    hint: string,
    districts: District[],
    tone: 'success' | 'neutral'
  ) => (
    <Card>
      <header className="border-b border-border px-4 py-3">
        <h2
          className={[
            'text-body font-semibold',
            tone === 'success' ? 'text-success' : 'text-foreground',
          ].join(' ')}
        >
          {title}
        </h2>
        <p className="mt-0.5 text-annot leading-4 text-muted-foreground">{hint}</p>
      </header>
      <div>
        {districts.map((district, index) => (
          <div
            key={`${district.name}-${index}`}
            className="flex items-baseline justify-between gap-4 border-b border-border px-4 py-2.5"
          >
            <span className="min-w-0 truncate text-app leading-5 text-foreground">
              {district.name}
            </span>
            <span className="flex shrink-0 items-baseline gap-3">
              {typeof district.count === 'number' ? (
                <MonoAnnotation>{tCma('listings', { count: district.count })}</MonoAnnotation>
              ) : null}
              <span className="font-mono text-app font-semibold text-foreground">
                {typeof district.median_price !== 'number' ? (
                  <MissingValue label={t('notEnoughData')} />
                ) : (
                  monthly(
                    currency
                      ? formatPrice(district.median_price, currency, locale)
                      : district.median_price.toLocaleString()
                  )
                )}
              </span>
            </span>
          </div>
        ))}
      </div>
    </Card>
  );

  return (
    // One column. The ledger sits in the narrow sidebar of the page, and two
    // columns there squeeze the district name out of existence - it was
    // truncated to zero width and the district became unreadable.
    <div className={['grid gap-4', className].filter(Boolean).join(' ')}>
      {hottest.length > 0
        ? renderList(t('areas.hottest'), t('areas.hottestHint'), hottest, 'success')
        : null}
      {coldest.length > 0
        ? renderList(t('areas.affordable'), t('areas.affordableHint'), coldest, 'neutral')
        : null}
    </div>
  );
}
