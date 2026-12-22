'use client';

import React, { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { downloadCMAPdf, shareCMAReport, stopSharingCMAReport } from '@/lib/api';

import type { CMAReport } from '@/lib/types';

interface StepExportProps {
  report: CMAReport | null;
  onReset: () => void;
}

/**
 * The export.
 *
 * The report leaves the browser as a PDF, as the raw JSON, or as a link the
 * reader can pass on. The link opens without an account until its owner takes
 * it back.
 */
export function StepExport({ report, onReset }: StepExportProps) {
  const t = useTranslations('cma.export');
  const locale = useLocale();
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [copiedLink, setCopiedLink] = useState(false);
  const [shareToken, setShareToken] = useState(report?.share_token ?? null);
  const [isSharing, setIsSharing] = useState(false);
  const [shareFailed, setShareFailed] = useState(false);

  const handleDownloadPdf = async () => {
    if (!report) return;

    setIsDownloading(true);
    setDownloadError(null);

    try {
      const blob = await downloadCMAPdf(report.id);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `cma-report-${report.id.slice(0, 8)}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      const message = err instanceof Error ? err.message : t('failedDownload');
      setDownloadError(message);
    } finally {
      setIsDownloading(false);
    }
  };

  const handleDownloadJson = () => {
    if (!report) return;

    const json = JSON.stringify(report, null, 2);
    const blob = new Blob([json], { type: 'application/json' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `cma-report-${report.id.slice(0, 8)}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  };

  const link = shareToken
    ? `${window.location.origin}/${locale}/cma/shared/${shareToken}`
    : null;

  /** Changes the link and says so when the change did not go through. */
  const changeLink = async (change: () => Promise<string | null>) => {
    setIsSharing(true);
    setShareFailed(false);
    try {
      const token = await change();
      setShareToken(token);
      return token;
    } catch {
      setShareFailed(true);
      return null;
    } finally {
      setIsSharing(false);
    }
  };

  const handleCopyLink = async () => {
    if (!report) return;
    const token = await changeLink(() => shareCMAReport(report.id));
    if (!token) return;
    try {
      await navigator.clipboard.writeText(
        `${window.location.origin}/${locale}/cma/shared/${token}`
      );
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2000);
    } catch {
      // The browser keeps the clipboard to itself. The link is on the page.
    }
  };

  const handleStopSharing = () => {
    if (!report) return;
    void changeLink(async () => {
      await stopSharingCMAReport(report.id);
      return null;
    });
  };

  if (!report) {
    return (
      <div className="flex flex-col gap-3">
        <p className="text-app text-muted-foreground">{t('noReport')}</p>
        <Button onClick={onReset} variant="outline" className="self-start">
          {t('createNew')}
        </Button>
      </div>
    );
  }

  return (
    <div className="flex max-w-xl flex-col gap-4">
      <h3 className="text-lede font-semibold text-foreground">{t('title')}</h3>

      <div className="flex flex-col border-t border-foreground">
        <div className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4 border-b border-border py-3">
          <span className="flex flex-col gap-0.5">
            <span className="text-app font-medium text-foreground">{t('pdfReport')}</span>
            <span className="text-annot text-muted-foreground">{t('professionalFormat')}</span>
          </span>
          <Button onClick={handleDownloadPdf} disabled={isDownloading}>
            {isDownloading ? t('downloading') : t('downloadPdf')}
          </Button>
        </div>

        <div className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4 border-b border-border py-3">
          <span className="flex flex-col gap-0.5">
            <span className="text-app font-medium text-foreground">{t('jsonData')}</span>
            <span className="text-annot text-muted-foreground">{t('rawDataExport')}</span>
          </span>
          <Button variant="outline" onClick={handleDownloadJson}>
            {t('downloadJson')}
          </Button>
        </div>

        <div className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4 border-b border-border py-3">
          <span className="flex flex-col gap-0.5">
            <span className="text-app font-medium text-foreground">{t('shareLink')}</span>
            <span className="text-annot text-muted-foreground">{t('copyShareableUrl')}</span>
          </span>
          <Button variant="outline" onClick={handleCopyLink} disabled={isSharing}>
            {copiedLink ? t('copied') : t('copyLink')}
          </Button>
          {link ? (
            <div className="col-span-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 pt-2">
              <a className="break-all font-mono text-annot text-foreground underline" href={link}>
                {link}
              </a>
              <Button variant="ghost" size="sm" onClick={handleStopSharing} disabled={isSharing}>
                {t('stopSharing')}
              </Button>
            </div>
          ) : null}
        </div>
      </div>

      {shareFailed ? (
        <p className="text-app text-destructive" role="alert">
          {t('failedShare')}
        </p>
      ) : null}

      {downloadError ? (
        <p className="text-app text-destructive" role="alert">
          {downloadError}
        </p>
      ) : null}

      <div className="flex flex-col gap-0.5 border-t border-foreground pt-2.5">
        <MonoAnnotation>
          {t('reportId')} {report.id}
        </MonoAnnotation>
        <MonoAnnotation>
          {t('created')} {new Date(report.created_at).toLocaleString()}
          {report.expires_at ? ` · ${t('expires')} ${new Date(report.expires_at).toLocaleString()}` : ''}
        </MonoAnnotation>
      </div>

      <Button onClick={onReset} variant="outline" className="self-start">
        {t('createNew')}
      </Button>
    </div>
  );
}
