'use client';

import React, { useState, useEffect } from 'react';
import { useTranslations } from 'next-intl';
import { Button } from '@/components/ui/button';
import { generateCMAReport } from '@/lib/api';
import type { Property, CMAComparable } from '@/lib/types';

import { ReportView } from './report-view';
import type { CMAReport } from '@/lib/types';

interface StepPreviewProps {
  subjectProperty: Property | null;
  comparables: CMAComparable[];
  report: CMAReport | null;
  onReportGenerated: (report: CMAReport) => void;
}

/** The step that asks the API for the report and shows it. */
export function StepPreview({
  subjectProperty,
  comparables,
  report,
  onReportGenerated,
}: StepPreviewProps) {
  const t = useTranslations('cma.preview');
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!report && subjectProperty?.id && comparables.length >= 3) {
      generateReport();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const generateReport = async () => {
    if (!subjectProperty?.id) {
      setError(t('noSubject'));
      return;
    }

    setIsGenerating(true);
    setError(null);

    try {
      const result = await generateCMAReport({
        subject_property_id: subjectProperty.id,
        comparable_ids: comparables.map((c) => c.property_id),
        min_comparables: 3,
        max_comparables: 6,
      });
      onReportGenerated(result);
    } catch (err) {
      const message = err instanceof Error ? err.message : t('failedGenerate');
      setError(message);
    } finally {
      setIsGenerating(false);
    }
  };

  if (isGenerating) {
    return (
      <p className="text-app text-muted-foreground" role="status">
        {t('generating')}
      </p>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col gap-3">
        <p className="text-app text-destructive" role="alert">
          {error}
        </p>
        <Button onClick={generateReport} className="self-start">
          {t('tryAgain')}
        </Button>
      </div>
    );
  }

  if (!report) {
    return (
      <div className="flex flex-col gap-3">
        <p className="text-app text-muted-foreground">{t('noReport')}</p>
        <Button onClick={generateReport} disabled={!subjectProperty?.id} className="self-start">
          {t('generateReport')}
        </Button>
      </div>
    );
  }

  return (
    <ReportView
      report={{
        ...report,
        subject_address: report.subject_address || subjectProperty?.address,
        subject_district: report.subject_district || subjectProperty?.district,
        subject_city: report.subject_city || subjectProperty?.city,
        subject_price: report.subject_price ?? subjectProperty?.price,
        subject_currency: report.subject_currency || subjectProperty?.currency,
      }}
    />
  );
}
