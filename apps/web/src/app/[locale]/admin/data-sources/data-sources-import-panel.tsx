'use client';

import { useTranslations } from 'next-intl';
import { FileUp, Loader2, Table, Upload } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';

import type { SheetInfo } from './data-sources-types';

/**
 * The modes the import panel opens on.
 *
 * The URL import and the file import read the same formats through the same
 * chain, so a deployment that reads no format at all is offered neither; the
 * register is always offered, and the portal is offered when the deployment
 * has a portal to fetch from.
 */
export type ImportMode = 'url' | 'file' | 'portal' | 'register';

// The formats the import chain accepts. Until the deployment has answered,
// the picker filters to these: the deployment may read fewer of them, and
// the server refuses what it cannot read - but the picker must not let
// every file of the disk through.
const CHAIN_SUFFIXES = ['.xlsx', '.xls', '.ods', '.csv'];

export interface ImportModeTabsProps {
  openMode: ImportMode;
  fileImportOffered: boolean;
  onModeChange: (mode: ImportMode) => void;
}

/**
 * The tabs that open the import panel on one of its modes.
 */
export function ImportModeTabs({
  openMode,
  fileImportOffered,
  onModeChange,
}: ImportModeTabsProps) {
  const t = useTranslations('pages.admin.dataSources');

  return (
    <div className="flex flex-wrap gap-2">
      {(['url', 'file', 'portal', 'register'] as const)
        // The deployment decides what the panel offers: a deployment
        // that reads no format at all has no file to offer. The
        // register is always offered - registering the source is how
        // the register gets into the deployment - and the panel says
        // what the deployment holds today.
        .filter((mode) => {
          // The URL import reads the same formats through the same
          // chain, so a deployment that reads no format at all is
          // offered neither.
          if (mode === 'file' || mode === 'url') return fileImportOffered;
          return true;
        })
        .map((mode) => (
          <button
            type="button"
            key={mode}
            onClick={() => onModeChange(mode)}
            aria-pressed={openMode === mode}
            className={`h-9 rounded-md border px-3 text-label font-medium transition-colors ${
              openMode === mode
                ? 'border-foreground bg-foreground text-background'
                : 'border-border bg-transparent text-foreground hover:bg-muted'
            } focus-visible:outline-2 focus-visible:outline-ring`}
          >
            {t(`importMode.${mode}`)}
          </button>
        ))}
    </div>
  );
}

export interface ImportPanelProps {
  openMode: ImportMode;
  fileUrl: string;
  onFileUrlChange: (value: string) => void;
  uploadFile: File | null;
  onUploadFileChange: (file: File | null) => void;
  sourceName: string;
  onSourceNameChange: (value: string) => void;
  sheets: SheetInfo[];
  selectedSheet: string;
  onSelectedSheetChange: (value: string) => void;
  headerRow: number;
  onHeaderRowChange: (value: number) => void;
  loading: boolean;
  loadingSheets: boolean;
  formatsNamed: boolean;
  readableFormats: string[];
  isExcelFile: (url: string) => boolean;
  isExcelFileObj: (file: File | null) => boolean;
  onLoadSheets: () => void;
  onLoadSheetsUpload: () => void;
  onIngest: () => void;
}

/**
 * The import panel: a file the operator names by its URL, or a file the
 * operator picks from the disk.
 */
export function ImportPanel({
  openMode,
  fileUrl,
  onFileUrlChange,
  uploadFile,
  onUploadFileChange,
  sourceName,
  onSourceNameChange,
  sheets,
  selectedSheet,
  onSelectedSheetChange,
  headerRow,
  onHeaderRowChange,
  loading,
  loadingSheets,
  formatsNamed,
  readableFormats,
  isExcelFile,
  isExcelFileObj,
  onLoadSheets,
  onLoadSheetsUpload,
  onIngest,
}: ImportPanelProps) {
  const t = useTranslations('pages.admin.dataSources');

  return (
    <div className="flex flex-col gap-4">
      <h2 className="m-0 flex items-center gap-2 text-app font-semibold text-foreground">
        <FileUp className="size-4" aria-hidden="true" />
        {t('import.title')}
      </h2>

      {openMode === 'url' ? (
        <div className="flex flex-col gap-1.5">
          <label htmlFor="fileUrl" className="text-app font-medium text-foreground">
            {t('import.fileUrl')}
          </label>
          <input
            id="fileUrl"
            className="rounded-md border border-border bg-background px-3 py-2 text-app"
            type="text"
            placeholder="https://example.com/data.xlsx"
            value={fileUrl}
            onChange={(e) => onFileUrlChange(e.target.value)}
            disabled={loading}
          />
          {formatsNamed ? (
            <MonoAnnotation>
              {t('import.fileUrlHint', { formats: readableFormats.join(', ') })}
            </MonoAnnotation>
          ) : null}
        </div>
      ) : (
        <div className="flex flex-col gap-1.5">
          <label htmlFor="fileUpload" className="text-app font-medium text-foreground">
            {t('import.selectFile')}
          </label>
          <input
            id="fileUpload"
            className="rounded-md border border-border bg-background px-3 py-2 text-app"
            type="file"
            accept={(formatsNamed ? readableFormats : CHAIN_SUFFIXES).join(',')}
            onChange={(e) => {
              onUploadFileChange(e.target.files?.[0] || null);
            }}
            disabled={loading}
          />
          <MonoAnnotation>{t('import.fileHint')}</MonoAnnotation>
          {formatsNamed ? (
            <MonoAnnotation>
              {t('import.fileFormats', { formats: readableFormats.join(', ') })}
            </MonoAnnotation>
          ) : null}
          {/* The sheet that ships with the repository. A path and
              nothing else: the panel has no catalogue of its own for
              it, and the README is where the sheet is explained. */}
          <MonoAnnotation className="mt-1 block">
            samples/properties-sample.xlsx
          </MonoAnnotation>
          {uploadFile ? (
            <MonoAnnotation className="mt-1 block">
              {t('import.selected')} {uploadFile.name} (
              {t('import.fileSize', {
                size: (uploadFile.size / 1024 / 1024).toFixed(2),
              })}
              )
            </MonoAnnotation>
          ) : null}
        </div>
      )}

      <div className="flex flex-col gap-1.5">
        <label htmlFor="sourceName" className="text-app font-medium text-foreground">
          {t('import.sourceName')}
        </label>
        <input
          id="sourceName"
          type="text"
          placeholder={t('import.sourceNamePlaceholder')}
          value={sourceName}
          onChange={(e) => onSourceNameChange(e.target.value)}
          disabled={loading}
          className="rounded-md border border-border bg-background px-3 py-2 text-app"
        />
      </div>

      {((openMode === 'url' && isExcelFile(fileUrl)) ||
        (openMode === 'file' && isExcelFileObj(uploadFile))) && (
        <div className="flex flex-col gap-4 border-t border-border pt-4">
          <h3 className="m-0 flex items-center gap-2 text-app font-semibold text-foreground">
            <Table className="size-4" aria-hidden="true" />
            {t('import.excelOptions')}
          </h3>

          <div>
            <Button
              variant="outline"
              size="sm"
              onClick={openMode === 'url' ? onLoadSheets : onLoadSheetsUpload}
              disabled={loadingSheets || loading}
            >
              {loadingSheets ? (
                <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Table className="mr-2 size-4" aria-hidden="true" />
              )}
              {t('import.loadSheets')}
            </Button>
          </div>

          {sheets.length > 0 ? (
            <>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="sheetSelect" className="text-app font-medium text-foreground">
                  {t('import.selectSheet')}
                </label>
                <select
                  id="sheetSelect"
                  className="rounded-md border border-border bg-background px-3 py-2 text-app"
                  value={selectedSheet}
                  onChange={(e) => onSelectedSheetChange(e.target.value)}
                  disabled={loading}
                >
                  {sheets.map((sheet) => (
                    <option key={sheet.name} value={sheet.name}>
                      {t('import.sheetOption', {
                        name: sheet.name,
                        count: sheet.rowCount,
                      })}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="headerRow" className="text-app font-medium text-foreground">
                  {t('import.headerRow')}
                </label>
                <input
                  id="headerRow"
                  className="rounded-md border border-border bg-background px-3 py-2 text-app"
                  type="number"
                  min="0"
                  value={headerRow}
                  onChange={(e) => onHeaderRowChange(parseInt(e.target.value) || 0)}
                  disabled={loading}
                />
              </div>
            </>
          ) : null}
        </div>
      )}

      <div>
        <Button onClick={onIngest} disabled={loading}>
          {loading ? (
            <>
              <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
              {t('import.importing')}
            </>
          ) : (
            <>
              <Upload className="mr-2 size-4" aria-hidden="true" />
              {t('import.action')}
            </>
          )}
        </Button>
      </div>
    </div>
  );
}
