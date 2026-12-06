'use client';

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import type { TooltipProps } from 'recharts';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { DEFAULT_CURRENCY, formatCompactPrice } from '@/lib/format';
import type { TCOProjection } from '@/lib/types';
import { useTranslations } from 'next-intl';

interface TCOProjectionChartProps {
  projections: TCOProjection[];
  className?: string;
  highlightYears?: number[];
  /** The scenario the projections belong to - the chart says whose they are. */
  scenarioName?: string;
}

export function TCOProjectionChart({
  projections,
  className,
  highlightYears = [5, 10, 20],
  scenarioName,
}: TCOProjectionChartProps) {
  const t = useTranslations('mortgage');
  const chartData = projections.map((proj) => ({
    year: proj.year,
    cumulative_cost: proj.cumulative_cost,
    cumulative_equity: proj.cumulative_equity,
    property_value: proj.property_value_estimate,
    loan_balance: proj.loan_balance,
    annual_cost: proj.annual_cost,
  }));

  // Find projection points for highlighted years
  const highlightPoints = projections.filter((p) => highlightYears.includes(p.year));

  /**
   * The ink of each series. The tooltip paints TEXT, and a series colour is
   * not a text colour - the light ramp measured 3.15 on the page for chart-3
   * and 3.76 for chart-8, under the 4.5 a text needs. The line keeps the
   * ramp (that is the series role); the label takes the ink.
   */
  const seriesInk: Record<string, string> = {
    cumulative_cost: 'hsl(var(--chart-8-ink))',
    cumulative_equity: 'hsl(var(--chart-2-ink))',
    property_value: 'hsl(var(--chart-1-ink))',
    loan_balance: 'hsl(var(--chart-3-ink))',
  };

  const renderTooltip = ({ active, payload, label }: TooltipProps<number, string>) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-background border rounded-lg p-3 shadow-lg">
          <p className="font-medium mb-2">{t('charts.projection.year', { year: label })}</p>
          {payload.map((entry, index) => {
            const ink = seriesInk[String(entry.dataKey)];
            return (
              <p key={index} className="text-app" style={ink ? { color: ink } : undefined}>
                {entry.name}:{' '}
                {entry.value !== undefined
                  ? formatCompactPrice(entry.value, DEFAULT_CURRENCY)
                  : 'N/A'}
              </p>
            );
          })}
        </div>
      );
    }
    return null;
  };

  return (
    <Card className={className}>
      <CardHeader>
        {scenarioName && (
          <p className="text-app font-medium text-muted-foreground">{scenarioName}</p>
        )}
        <CardTitle>{t('charts.projection.title')}</CardTitle>
        <CardDescription>{t('charts.projection.description')}</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="h-72" role="img" aria-label={t('charts.projection.ariaLabel')}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
              <XAxis
                dataKey="year"
                tick={{ fontSize: 11 }}
                tickLine={false}
                label={{ value: t('charts.projection.years'), position: 'bottom', fontSize: 12 }}
              />
              <YAxis
                tick={{ fontSize: 11 }}
                tickLine={false}
                tickFormatter={(value) => formatCompactPrice(value, DEFAULT_CURRENCY)}
                domain={['auto', 'auto']}
              />
              <Tooltip content={renderTooltip} />
              <Legend />
              <Line
                type="monotone"
                dataKey="cumulative_cost"
                stroke="hsl(var(--chart-8))"
                strokeWidth={2}
                dot={false}
                name={t('charts.projection.totalCost')}
              />
              <Line
                type="monotone"
                dataKey="cumulative_equity"
                stroke="hsl(var(--chart-2))"
                strokeWidth={2}
                dot={false}
                name={t('charts.projection.equityBuilt')}
              />
              <Line
                type="monotone"
                dataKey="property_value"
                stroke="hsl(var(--chart-1))"
                strokeWidth={2}
                dot={false}
                name={t('charts.projection.propertyValue')}
              />
              <Line
                type="monotone"
                dataKey="loan_balance"
                stroke="hsl(var(--chart-3))"
                strokeWidth={2}
                dot={false}
                name={t('charts.projection.loanBalance')}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Key Milestones */}
        <div className="grid grid-cols-3 gap-4 mt-4 pt-4 border-t">
          {highlightPoints.map((point) => (
            <div key={point.year} className="text-center p-2 bg-muted/50 rounded">
              <p className="text-app font-medium">
                {t('charts.projection.year', { year: point.year })}
              </p>
              <div className="mt-1 space-y-1">
                <p className="text-annot text-muted-foreground">
                  {`${t('charts.projection.cost')} ${formatCompactPrice(point.cumulative_cost, DEFAULT_CURRENCY)}`}
                </p>
                <p className="text-annot text-muted-foreground">
                  {`${t('charts.projection.equity')} ${formatCompactPrice(point.cumulative_equity, DEFAULT_CURRENCY)}`}
                </p>
                <p className="text-annot text-muted-foreground">
                  {`${t('charts.projection.value')} ${formatCompactPrice(point.property_value_estimate, DEFAULT_CURRENCY)}`}
                </p>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
