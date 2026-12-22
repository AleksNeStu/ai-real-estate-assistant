'use client';

import { heatmapLegendColors } from './heatmap-colors';
import type { HeatmapMode } from './property-map-utils';
import { formatCompactPrice } from '@/lib/format';
import { useTranslations } from 'next-intl';

interface HeatmapLegendProps {
  mode: HeatmapMode;
  minValue?: number;
  maxValue?: number;
  /** The currency the listings on the map are priced in. */
  currency?: string;
  locale?: string;
  className?: string;
}

/** The message key of each mode's label (search.heatmapLegend.*). */
const MODE_LABEL_KEY: Record<HeatmapMode, 'density' | 'price' | 'pricePerSqm' | 'yield'> = {
  density: 'density',
  price: 'price',
  price_per_sqm: 'pricePerSqm',
  yield: 'yield',
};
function formatValue(
  value: number | undefined,
  mode: HeatmapMode,
  currency: string,
  locale: string
): string {
  if (value === undefined) return '-';

  if (mode === 'density') return '';
  if (mode === 'yield') return `${value.toFixed(1)}%`;

  // Price and price_per_sqm, in the currency of the listings themselves -
  // the legend used to spell a dollar sign into every price.
  return formatCompactPrice(value, currency, locale);
}

export default function HeatmapLegend({
  mode,
  minValue,
  maxValue,
  currency = 'PLN',
  locale = 'pl-PL',
  className = '',
}: HeatmapLegendProps) {
  const t = useTranslations('search.heatmapLegend');
  const label = t(MODE_LABEL_KEY[mode]);
  // The legend paints the very same constants the map layer uses.
  const gradientColors = heatmapLegendColors(mode).join(', ');

  return (
    <div
      className={`bg-background/95 backdrop-blur-sm rounded-lg border shadow-sm p-2 ${className}`}
      role="figure"
      aria-label={t('aria', { label })}
    >
      <div className="text-annot font-medium text-muted-foreground mb-1">{label}</div>
      <div
        className="h-3 rounded-sm"
        style={{
          background: `linear-gradient(to right, ${gradientColors})`,
        }}
      />
      {/* Density has no unit: the ramp runs from few listings to many. */}
      {mode === 'density' ? null : (
        <div className="flex justify-between mt-1">
          <span className="text-annot text-muted-foreground">
            {formatValue(minValue, mode, currency, locale)}
          </span>
          <span className="text-annot text-muted-foreground">
            {formatValue(maxValue, mode, currency, locale)}
          </span>
        </div>
      )}
    </div>
  );
}
