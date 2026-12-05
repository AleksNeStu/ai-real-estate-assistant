'use client';

import React, { useState } from 'react';
import { Button } from '@/components/ui/button';
import { useTranslations } from 'next-intl';
import { ThumbsUp, ThumbsDown } from 'lucide-react';
import { submitFeedback } from '@/lib/api';

interface RelevanceRatingProps {
  /** The search query that produced this result */
  query: string;
  /** The property ID being rated */
  propertyId: string;
}

export function RelevanceRating({ query, propertyId }: RelevanceRatingProps) {
  const t = useTranslations('search.feedback');
  const [submitted, setSubmitted] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);

  const handleRate = async (rating: number) => {
    if (loading || submitted) return;
    setLoading(true);
    setError(false);
    try {
      await submitFeedback(query, propertyId, rating);
      setSubmitted(true);
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  };

  if (submitted) {
    return <p className="text-annot text-muted-foreground italic">{t('thanks')}</p>;
  }

  return (
    <div className="flex items-center gap-1">
      <span className="text-annot text-muted-foreground mr-1">{t('helpful')}</span>
      <Button
        type="button"
        variant="ghost"
        size="icon"
        onClick={() => handleRate(5)}
        disabled={loading}
        className="size-7 hover:bg-success/15 dark:hover:bg-success/30"
        aria-label={t('thumbsUp')}
        title={t('thumbsUp')}
      >
        <ThumbsUp className="h-4 w-4 text-success dark:text-success" />
      </Button>
      <Button
        type="button"
        variant="ghost"
        size="icon"
        onClick={() => handleRate(1)}
        disabled={loading}
        className="size-7 hover:bg-destructive/15 dark:hover:bg-destructive/30"
        aria-label={t('thumbsDown')}
        title={t('thumbsDown')}
      >
        <ThumbsDown className="h-4 w-4 text-destructive dark:text-destructive" />
      </Button>
      {error && <span className="text-annot text-destructive ml-1">{t('error')}</span>}
    </div>
  );
}
