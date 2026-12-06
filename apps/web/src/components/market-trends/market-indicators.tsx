'use client';

import { useTranslations } from 'next-intl';

import { Card } from '@/components/ui/card';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import type { MarketIndicators } from '@/lib/types';

/**
 * The indicators of one market.
 *
 * The indicators are a list of numbers, so they are drawn as a ledger: a
 * label on the left, the number in mono on the right, a hairline between
 * the rows. The panel names the market it is about - the city, or every
 * city when the view is not narrowed to one.
 *
 * Every number is the one the API returned. The panel adds no estimate and
 * no comparison of its own.
 */

export interface MarketIndicatorsPanelProps {
  indicators: MarketIndicators;
  /** The city the view is narrowed to, or null when it covers every city. */
  city: string | null;
  /** The price per m² of the last period of the trends, when there is one. */
  pricePerSqm?: number | null;
  className?: string;
}

export function MarketIndicatorsPanel({
  indicators,
  city,
  pricePerSqm,
  className,
}: MarketIndicatorsPanelProps) {
  const t = useTranslations('pages.marketTrends');

  // The API sends null for a change it cannot compute, so the number is
  // read the way it arrives - null and missing mean the same here.
  const change = indicators.avg_price_change_1y ?? undefined;
  const trend = indicators.overall_trend;
  const trendTone =
    trend === 'rising' ? 'success' : trend === 'falling' ? 'destructive' : 'neutral';
  const changeTone =
    change === undefined
      ? 'neutral'
      : change > 0
        ? 'success'
        : change < 0
          ? 'destructive'
          : 'neutral';

  // A count the API could not compute arrives as null: it is a dash with a
  // reason, never a zero.
  const count = (value: number | null | undefined): string | null =>
    typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString() : null;

  const rows: Array<{ label: string; value: string | null; tone?: 'success' | 'destructive' }> = [
    {
      label: t('stats.overallTrend'),
      value: trend && trend !== 'insufficient_data' ? t(`trend.${trend}`) : null,
      ...(trendTone === 'neutral' ? {} : { tone: trendTone }),
    },
    {
      label: t('stats.change12m'),
      value: change === undefined ? null : `${change > 0 ? '+' : ''}${change.toFixed(1)}%`,
      ...(changeTone === 'neutral' ? {} : { tone: changeTone }),
    },
    {
      label: t('stats.totalListings'),
      value: count(indicators.total_listings),
    },
    {
      label: t('stats.new7d'),
      value: count(indicators.new_listings_7d),
    },
    {
      label: t('stats.priceDrops7d'),
      value: count(indicators.price_drops_7d),
    },
    {
      label: t('stats.pricePerSqm'),
      value:
        pricePerSqm === null || pricePerSqm === undefined
          ? null
          : Math.round(pricePerSqm).toLocaleString(),
    },
  ];

  return (
    <Card className={className}>
      <header className="border-b border-border px-4 py-3">
        <h2 className="text-body font-semibold text-foreground">
          {t('panels.indicatorsTitle', { city: city ?? t('stats.allCities') })}
        </h2>
      </header>

      <div>
        {rows.map((row) => (
          <div
            key={row.label}
            data-testid="indicator-row"
            className="flex items-baseline justify-between gap-4 border-b border-border px-4 py-2.5"
          >
            <span className="text-label leading-5 text-muted-foreground">{row.label}</span>
            <MonoAnnotation
              className={[
                'text-body font-semibold',
                row.tone === 'success'
                  ? 'text-success'
                  : row.tone === 'destructive'
                    ? 'text-destructive'
                    : '',
              ]
                .filter(Boolean)
                .join(' ')}
            >
              {row.value ?? <MissingValue label={t('notEnoughData')} />}
            </MonoAnnotation>
          </div>
        ))}
      </div>

      <p className="px-4 py-3 text-annot text-muted-foreground">{t('panels.indicatorsNote')}</p>
    </Card>
  );
}

/** A number the data cannot give: a dash, and why. */
export function MissingValue({ label }: { label: string }) {
  return (
    <span className="inline-flex items-baseline gap-2">
      <span className="font-sans text-annot font-normal text-muted-foreground">{label}</span>
      <span aria-hidden="true">—</span>
    </span>
  );
}
