'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';

import { buildHeaders, getApiUrl } from '@/lib/api/client';
import type { CatalogueStats } from '@/lib/types';
import { Section } from '@/components/landing/section';
import { StillMap } from '@/components/map/still-map';
import { summariseFromStats } from '@/components/market-trends/city-market-stats';
import { discSize } from '@/lib/map-marker-html';

/**
 * The data and coverage section.
 *
 * The numbers are the catalogue's own, on the country they belong to: the demo
 * shows what it actually holds. Beside it stands how much of Poland the price
 * register can answer for, the silent counties included. Nothing here is typed
 * in by hand.
 */
export function DataCoverage({
  initialStats = null,
  counties,
  silent,
}: {
  /** The catalogue as the server read it; without it the browser asks. */
  initialStats?: CatalogueStats | null;
  /** The counties of Poland, and those whose sales come without the town. */
  counties: number;
  silent: number;
}) {
  const t = useTranslations('landing');
  const [stats, setStats] = useState<CatalogueStats | null>(initialStats);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (initialStats) return;
    let cancelled = false;

    async function load() {
      try {
        const response = await fetch(`${getApiUrl()}/catalogue/stats`, {
          headers: buildHeaders(),
        });
        if (!response.ok) throw new Error(`catalogue stats failed: ${response.status}`);
        const data = (await response.json()) as CatalogueStats;
        if (!cancelled) setStats(data);
      } catch {
        // The section still renders, and says why its numbers are missing.
        if (!cancelled) setFailed(true);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [initialStats]);

  const cities = useMemo(
    () => (stats ? summariseFromStats(stats).filter((city) => city.listingCount > 0) : []),
    [stats]
  );

  return (
    <Section id="data" reveal>
      <div className="mb-10 grid grid-cols-1 gap-x-14 gap-y-4 lg:grid-cols-2">
        <h2 className="text-section font-semibold">{t('data.title')}</h2>
        <div className="flex flex-col gap-3">
          <p className="max-w-measure text-muted-foreground">{t('data.body')}</p>
          <p className="m-0 flex items-center gap-2 text-label">
            <span className="h-2 w-2 shrink-0 rounded-full bg-warning" aria-hidden="true" />
            {t('data.noLiveFeed')}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-10 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] lg:gap-14">
        <div className="flex flex-col gap-2.5">
          <StillMap
            name="poland"
            label={t('data.mapLabel')}
            className="aspect-4/3 rounded-lg border border-border"
            marks={cities.map((city) => ({
              key: city.city,
              lon: city.lon,
              lat: city.lat,
              content: (
                <span className="flex flex-col items-center gap-0.5">
                  <span
                    className="map-disc"
                    style={{
                      minWidth: discSize(city.listingCount),
                      height: discSize(city.listingCount),
                    }}
                  >
                    {city.listingCount}
                  </span>
                  <span className="rounded-sm bg-popover px-1 text-annot font-medium text-foreground">
                    {city.catalogueName ?? city.label}
                  </span>
                </span>
              ),
            }))}
          />
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-annot text-muted-foreground">
            {failed ? (
              <p className="m-0" role="status">
                {t('data.failed')}
              </p>
            ) : (
              <span className="font-mono">
                {stats
                  ? t('data.catalogueSummary', { count: stats.total, agents: stats.agents })
                  : ''}
              </span>
            )}
            <span>{t('data.catalogueNote')}</span>
          </div>
        </div>

        <div className="flex flex-col gap-2.5">
          <h3 className="m-0 text-body font-semibold">{t('data.registerTitle')}</h3>
          <dl className="m-0 border-t border-foreground">
            {[
              { value: counties - silent, label: t('data.registerTown') },
              { value: silent, label: t('data.registerSilent') },
            ].map((row) => (
              <div
                key={row.label}
                className="flex flex-row-reverse items-baseline justify-end gap-4 border-b border-border py-3"
              >
                <dt className="text-app text-muted-foreground">{row.label}</dt>
                <dd className="m-0 w-12 shrink-0 font-mono text-h3 font-semibold">{row.value}</dd>
              </div>
            ))}
          </dl>

          <h3 className="m-0 mt-5 text-body font-semibold">{t('data.adaptersTitle')}</h3>
          <div className="flex flex-wrap gap-1.5">
            {(t.raw('data.adapters') as string[]).map((adapter) => (
              <span
                key={adapter}
                className="rounded-sm border border-border px-2 py-0.75 text-label"
              >
                {adapter}
              </span>
            ))}
          </div>
          <span className="text-annot text-muted-foreground">{t('data.adaptersNote')}</span>
        </div>
      </div>
    </Section>
  );
}
