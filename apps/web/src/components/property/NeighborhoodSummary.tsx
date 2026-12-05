'use client';

import React, { useEffect, useState } from 'react';
import { MessageSquareText } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { neighborhoodSummaryApi } from '@/lib/api';
import { cn } from '@/lib/utils';

interface NeighborhoodSummaryProps {
  city?: string | null;
  neighborhood?: string | null;
  propertyType?: string | null;
  rooms?: number | null;
  area_sqm?: number | null;
  language?: string;
  maxSentences?: number;
  className?: string;
}

/**
 * 2-3 sentence AI summary of a neighborhood for a property detail page.
 *
 * Shows a skeleton while the LLM call is in flight. An empty answer says
 * there is no summary for the area, and a failure says the summary is not
 * available - neither leaves a spinner turning. The summary is labelled as
 * the model's words: it carries no source.
 */
export function NeighborhoodSummary({
  city,
  neighborhood,
  propertyType,
  rooms,
  area_sqm,
  language = 'en',
  maxSentences = 3,
  className,
}: NeighborhoodSummaryProps) {
  const t = useTranslations();
  const [summary, setSummary] = useState<string | null>(null);
  const [loading, setLoading] = useState(Boolean(city || neighborhood));
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Skip if neither city nor neighborhood is provided
    if (!city && !neighborhood) {
      return;
    }
    let cancelled = false;
    // Prop-driven fetch is the natural pattern here; setting state directly
    // is intentional.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);
    setError(null);
    neighborhoodSummaryApi({
      city: city ?? undefined,
      neighborhood: neighborhood ?? undefined,
      property_type: propertyType ?? undefined,
      rooms: rooms ?? undefined,
      area_sqm: area_sqm ?? undefined,
      language,
      max_sentences: maxSentences,
    })
      .then((res: { summary?: string | null }) => {
        if (cancelled) return;
        setSummary(typeof res?.summary === 'string' ? res.summary : '');
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        // Don't surface a noisy error to the user; just log it.
        const msg = err instanceof Error ? err.message : 'failed';
        console.warn('Neighborhood summary failed:', err);
        setError(msg);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // Re-fetch only when the inputs materially change.
  }, [city, neighborhood, propertyType, rooms, area_sqm, language, maxSentences]);

  if (!city && !neighborhood) return null;

  const place = [neighborhood, city].filter(Boolean).join(', ');

  return (
    <section
      data-testid="neighborhood-summary"
      className={cn('flex items-start gap-3 border-t border-border pt-4', className)}
      aria-live="polite"
    >
      <MessageSquareText className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
      <div className="min-w-0 flex-1">
        <h2 className="text-h3 font-semibold text-foreground">{place}</h2>
        {/* The summary is written by a model and cites nothing: it says so. */}
        <p className="mt-0.5 text-annot text-muted-foreground">{t('neighborhood.aiLabel')}</p>
        {loading ? (
          <div
            data-testid="neighborhood-summary-loading"
            className="mt-2 space-y-2"
            aria-busy="true"
          >
            <div className="h-3 w-11/12 rounded bg-muted animate-pulse" />
            <div className="h-3 w-9/12 rounded bg-muted animate-pulse" />
            <div className="h-3 w-7/12 rounded bg-muted animate-pulse" />
            <span className="sr-only">{t('neighborhood.loadingSummary')}</span>
          </div>
        ) : summary && summary.trim() ? (
          <p className="mt-2 text-app leading-relaxed text-foreground">{summary}</p>
        ) : error ? (
          <p className="mt-2 text-app text-muted-foreground">
            {t('neighborhood.summaryUnavailable')}
          </p>
        ) : (
          <p className="mt-2 text-app text-muted-foreground">{t('neighborhood.noSummary')}</p>
        )}
      </div>
    </section>
  );
}

export default NeighborhoodSummary;
