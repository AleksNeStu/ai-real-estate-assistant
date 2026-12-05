'use client';

import { Download } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { CONTROL_CLASS, MONO_CONTROL_CLASS, LABEL_CLASS } from './search-constants';
import type { SearchModel } from './use-search-query';

/** The export of the current results. */
export function ExportPanel({ model }: { model: SearchModel }) {
  const {
    csvDecimal,
    csvDelimiter,
    exportColumns,
    exportError,
    exportFormat,
    exportIncludeHeader,
    exporting,
    handleExport,
    loading,
    query,
    results,
    setCsvDecimal,
    setCsvDelimiter,
    setExportColumns,
    setExportFormat,
    setExportIncludeHeader,
    t,
    tCommon,
  } = model;
  return (
    <>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="export-format" className={LABEL_CLASS}>
          {t('export.format')}
        </label>
        <select
          id="export-format"
          className={CONTROL_CLASS}
          value={exportFormat}
          onChange={(e) => setExportFormat(e.target.value)}
          aria-label={t('export.format')}
          disabled={loading || results.length === 0}
        >
          <option value="csv">{t('export.csv')}</option>
          <option value="xlsx">{t('export.excel')}</option>
          <option value="json">{t('export.json')}</option>
          <option value="md">{t('export.markdown')}</option>
          <option value="pdf">{t('export.pdf')}</option>
        </select>
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="export-columns" className={LABEL_CLASS}>
          {t('export.columns')}
        </label>
        <input
          id="export-columns"
          className={MONO_CONTROL_CLASS}
          value={exportColumns}
          onChange={(e) => setExportColumns(e.target.value)}
          placeholder={t('export.columnsPlaceholder')}
          aria-label={t('export.columns')}
          disabled={loading}
        />
      </div>

      {exportFormat === 'csv' ? (
        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="csv-delimiter" className={LABEL_CLASS}>
              {t('export.delimiter')}
            </label>
            <select
              id="csv-delimiter"
              className={CONTROL_CLASS}
              value={csvDelimiter}
              onChange={(e) => setCsvDelimiter(e.target.value)}
              aria-label={t('export.delimiter')}
              disabled={loading}
            >
              <option value=",">{t('export.delimiterComma')}</option>
              <option value=";">{t('export.delimiterSemicolon')}</option>
            </select>
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="csv-decimal" className={LABEL_CLASS}>
              {t('export.decimalSeparator')}
            </label>
            <select
              id="csv-decimal"
              className={CONTROL_CLASS}
              value={csvDecimal}
              onChange={(e) => setCsvDecimal(e.target.value)}
              aria-label={t('export.decimalSeparator')}
              disabled={loading}
            >
              <option value=".">{t('export.decimalDot')}</option>
              <option value=",">{t('export.decimalComma')}</option>
            </select>
          </div>
          <label className="flex items-center gap-2 text-label text-foreground">
            <input
              type="checkbox"
              checked={exportIncludeHeader}
              onChange={(e) => setExportIncludeHeader(e.target.checked)}
              aria-label={t('export.includeHeader')}
              disabled={loading}
            />
            {t('export.includeHeader')}
          </label>
        </div>
      ) : null}

      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={handleExport}
        disabled={exporting || !query.trim() || results.length === 0}
        aria-label={exporting ? tCommon('exporting') : tCommon('export')}
        className="w-full justify-center"
      >
        <Download className="mr-1.5 size-3.5" aria-hidden="true" />
        {exporting ? tCommon('exporting') : tCommon('export')}
      </Button>
      <MonoAnnotation>{t('export.hint')}</MonoAnnotation>

      {exportError ? (
        <div className="text-annot text-destructive" role="alert">
          {exportError}
        </div>
      ) : null}
    </>
  );
}
