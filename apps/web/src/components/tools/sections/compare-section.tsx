'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { comparePropertiesApi, exportPropertiesByIds } from '@/lib/api';
import { userErrorMessage } from '@/lib/api/error-message';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm } from '../tool-form';
import { useToolCall } from '../use-tool-call';
import { toolCount, toolMoney } from './format';

type ExportFormat = 'csv' | 'xlsx' | 'json' | 'md' | 'pdf';

const SELECT_CLASS = 'h-10 rounded-md border border-input bg-background px-3 text-app';

function splitList(value: string): string[] {
  return value
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean);
}

export function CompareSection() {
  const t = useTranslations('pages.tools');
  const tError = useTranslations('error');
  const locale = useLocale();
  const [ids, setIds] = useState('');
  const [exportFormat, setExportFormat] = useState<ExportFormat>('csv');
  const [exportColumns, setExportColumns] = useState('');
  const [includeHeader, setIncludeHeader] = useState(true);
  const [csvDelimiter, setCsvDelimiter] = useState(',');
  const [csvDecimal, setCsvDecimal] = useState('.');
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const call = useToolCall<Awaited<ReturnType<typeof comparePropertiesApi>>>();

  const submit = () => {
    const propertyIds = splitList(ids);
    if (!propertyIds.length) {
      call.invalid(t('compare.needIds'));
      return;
    }
    void call.run(() => comparePropertiesApi(propertyIds));
  };

  const runExport = async () => {
    setExportError(null);
    const propertyIds = splitList(ids);
    if (!propertyIds.length) {
      setExportError(t('compare.needIds'));
      return;
    }
    setExporting(true);
    try {
      const columns = splitList(exportColumns);
      const { filename, blob } = await exportPropertiesByIds(propertyIds, exportFormat, {
        columns: columns.length ? columns : undefined,
        include_header: includeHeader,
        csv_delimiter: exportFormat === 'csv' ? csvDelimiter : undefined,
        csv_decimal: exportFormat === 'csv' ? csvDecimal : undefined,
      });
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.URL.revokeObjectURL(url);
    } catch (failure: unknown) {
      setExportError(userErrorMessage(failure, tError));
    } finally {
      setExporting(false);
    }
  };

  const summary = call.data?.summary;

  return (
    <ToolForm
      title={t('compare.title')}
      onSubmit={submit}
      error={call.error ?? exportError}
      hint={call.hint}
      actions={
        <>
          <Button type="submit" disabled={call.loading}>
            {call.loading ? t('compare.comparing') : t('compare.compare')}
          </Button>
          {/* The export is the second path: quiet, never a second teal button. */}
          <Button type="button" variant="outline" disabled={exporting} onClick={runExport}>
            {exporting ? t('compare.exporting') : t('compare.export')}
          </Button>
        </>
      }
      output={
        call.data ? (
          <ToolOutput name="compare_properties" raw={call.data}>
            <div className="flex flex-col">
              <p className="m-0">
                {t('fields.count', { value: toolCount(summary?.count, locale) })}
              </p>
              <p className="m-0">
                {t('fields.minPrice', { value: toolMoney(summary?.min_price, locale) })}
              </p>
              <p className="m-0">
                {t('fields.maxPrice', { value: toolMoney(summary?.max_price, locale) })}
              </p>
              <p className="m-0">
                {t('fields.diff', { value: toolMoney(summary?.price_difference, locale) })}
              </p>
            </div>
          </ToolOutput>
        ) : null
      }
    >
      <ToolField
        id="compare-ids"
        label={t('compare.ids')}
        placeholder={t('compare.ids')}
        value={ids}
        onChange={(e) => setIds(e.target.value)}
      />
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <select
          className={SELECT_CLASS}
          value={exportFormat}
          onChange={(e) => setExportFormat(e.target.value as ExportFormat)}
          aria-label={t('compare.exportFormat')}
        >
          <option value="csv">CSV</option>
          <option value="xlsx">Excel</option>
          <option value="json">JSON</option>
          <option value="md">Markdown</option>
          <option value="pdf">PDF</option>
        </select>
        <ToolField
          id="compare-columns"
          label={t('compare.exportColumns')}
          placeholder={t('columnsHint')}
          value={exportColumns}
          onChange={(e) => setExportColumns(e.target.value)}
        />
      </div>
      {exportFormat === 'csv' ? (
        <div className="grid grid-cols-2 gap-3">
          <select
            className={SELECT_CLASS}
            value={csvDelimiter}
            onChange={(e) => setCsvDelimiter(e.target.value)}
            aria-label={t('compare.csvDelimiter')}
          >
            <option value=",">{t('compare.comma')}</option>
            <option value=";">{t('compare.semicolon')}</option>
          </select>
          <select
            className={SELECT_CLASS}
            value={csvDecimal}
            onChange={(e) => setCsvDecimal(e.target.value)}
            aria-label={t('compare.csvDecimal')}
          >
            <option value=".">{t('compare.dot')}</option>
            <option value=",">{t('compare.comma')}</option>
          </select>
          <label className="col-span-2 flex items-center gap-2 text-app">
            <input
              type="checkbox"
              checked={includeHeader}
              onChange={(e) => setIncludeHeader(e.target.checked)}
            />
            {t('compare.includeHeader')}
          </label>
        </div>
      ) : null}
    </ToolForm>
  );
}
