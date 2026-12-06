'use client';

import { useTranslations } from 'next-intl';

/**
 * One factor of the neighbourhood score. A factor nobody could measure has
 * no bar and a dash - never a zero, which would say the place is bad.
 */
export function ScoreBar({
  label,
  score,
  weight,
}: {
  label: string;
  score: number | null;
  weight: string;
}) {
  const t = useTranslations('pages.tools');
  const color = (value: number): string => {
    if (value >= 85) return 'bg-success';
    if (value >= 70) return 'bg-chart-7';
    if (value >= 40) return 'bg-warning';
    return 'bg-destructive';
  };

  return (
    <div>
      <div className="mb-1 flex justify-between">
        <span className="text-app font-medium">{label}</span>
        <span className="font-mono text-app text-muted-foreground">
          {t('neighborhood.scoreBar', {
            score: score === null ? '—' : score.toFixed(1),
            weight,
          })}
        </span>
      </div>
      <div className="h-2.5 w-full rounded-full bg-muted">
        {score !== null ? (
          <div className={`h-2.5 rounded-full ${color(score)}`} style={{ width: `${score}%` }} />
        ) : null}
      </div>
    </div>
  );
}
