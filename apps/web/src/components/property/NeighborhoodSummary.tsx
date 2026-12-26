'use client';

import React, { useEffect, useRef, useState } from 'react';
import { MessageSquareText } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';

import { noAnswerOf } from '@/components/model/no-answer';
import { Button } from '@/components/ui/button';
import { neighborhoodSummaryApi } from '@/lib/api';
import { hasPage } from '@/lib/distribution';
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
 * The model is asked when the visitor asks for it: every open listing used to
 * spend one of their free questions on a text they may not have wanted. An
 * empty answer says there is no summary for the area, and a failure says why -
 * neither leaves a spinner turning. The summary is labelled as the model's
 * words: it carries no source.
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
  const locale = useLocale();
  const [summary, setSummary] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Counts the requests: an answer for another listing is not shown.
  const asked = useRef(0);

  useEffect(() => {
    asked.current += 1;
    setSummary(null);
    setLoading(false);
    setError(null);
  }, [city, neighborhood, language]);

  if (!city && !neighborhood) return null;

  const ask = () => {
    const mine = ++asked.current;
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
        if (mine !== asked.current) return;
        setSummary(typeof res?.summary === 'string' ? res.summary : '');
      })
      .catch((err: unknown) => {
        if (mine !== asked.current) return;
        const reason = noAnswerOf(err, locale);
        setError(
          reason
            ? t(`model.reasons.${reason.message}.title`)
            : t('neighborhood.summaryUnavailable')
        );
      })
      .finally(() => {
        if (mine === asked.current) setLoading(false);
      });
  };

  // A model writes it. A distribution without the assistant has no model to ask.
  if (!hasPage('/chat')) return null;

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
          <p className="mt-2 max-w-measure text-app leading-relaxed text-foreground">{summary}</p>
        ) : summary !== null ? (
          <p className="mt-2 text-app text-muted-foreground">{t('neighborhood.noSummary')}</p>
        ) : (
          <>
            {error ? <p className="mt-2 text-app text-muted-foreground">{error}</p> : null}
            <Button type="button" variant="outline" size="sm" className="mt-2" onClick={ask}>
              {t('neighborhood.askSummary')}
            </Button>
          </>
        )}
      </div>
    </section>
  );
}

export default NeighborhoodSummary;
