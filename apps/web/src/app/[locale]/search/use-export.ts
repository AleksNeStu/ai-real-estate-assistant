'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { exportPropertiesBySearch, ApiError } from '@/lib/api';
import type { SearchResultItem } from '@/lib/types';
import { userErrorMessage } from '@/lib/api/error-message';

/** The export of the current search: the format, its options and the download. */
interface UseExportArgs {
  query: string;
  results: SearchResultItem[];
  sortBy: string;
  sortOrder: string;
  buildFilters: () => { filters?: Record<string, unknown>; error?: string };
}

export function useExport({ query, results, sortBy, sortOrder, buildFilters }: UseExportArgs) {
  const t = useTranslations('search');
  const tError = useTranslations('error');
  const [exportFormat, setExportFormat] = useState<string>('csv');
  const [exportColumns, setExportColumns] = useState<string>('');
  const [exportIncludeHeader, setExportIncludeHeader] = useState<boolean>(true);
  const [csvDelimiter, setCsvDelimiter] = useState<string>(',');
  const [csvDecimal, setCsvDecimal] = useState<string>('.');
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const handleExport = async () => {
    setExporting(true);
    setExportError(null);
    try {
      if (!query.trim()) {
        setExportError(t('errors.emptyQuery'));
        return;
      }

      const { filters, error: filterError } = buildFilters();
      if (filterError) {
        setExportError(filterError);
        return;
      }

      const searchPayload = {
        query,
        limit: Math.max(results.length, 10) || 10,
        sort_by: sortBy as 'relevance' | 'price' | 'price_per_sqm' | 'area_sqm' | 'year_built',
        sort_order: sortOrder as 'asc' | 'desc',
        filters,
      };
      const columns = exportColumns
        .split(',')
        .map((c) => c.trim())
        .filter(Boolean);
      const { filename, blob } = await exportPropertiesBySearch(
        searchPayload,
        exportFormat as 'csv' | 'xlsx' | 'json' | 'md' | 'pdf',
        {
          columns: columns.length ? columns : undefined,
          include_header: exportIncludeHeader,
          csv_delimiter: exportFormat === 'csv' ? csvDelimiter : undefined,
          csv_decimal: exportFormat === 'csv' ? csvDecimal : undefined,
        }
      );
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      if (err instanceof ApiError) {
        setExportError(userErrorMessage(err, tError));
      } else {
        setExportError(t('errors.exportFailed'));
      }
    } finally {
      setExporting(false);
    }
  };

  return {
    exportFormat,
    setExportFormat,
    exportColumns,
    setExportColumns,
    exportIncludeHeader,
    setExportIncludeHeader,
    csvDelimiter,
    setCsvDelimiter,
    csvDecimal,
    setCsvDecimal,
    exporting,
    exportError,
    handleExport,
  };
}
