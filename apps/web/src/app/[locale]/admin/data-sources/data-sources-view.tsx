'use client';

import { useState, useEffect, useCallback } from 'react';
import { useTranslations } from 'next-intl';
import { CheckCircle2, Upload, X } from 'lucide-react';

import { PortalLedger, SourceLedger } from '@/components/admin/source-ledger';
import { useCapabilities } from '@/hooks/useCapabilities';
import {
  DeleteConfirmDialog,
  EditDataSourceDialog,
} from '@/components/admin/data-sources';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { SectionHeader } from '@/components/ui/page-header';
import { ErrorState, LoadingState } from '@/components/ui/states';
import {
  listDataSources,
  syncDataSource,
  deleteDataSource,
  updateDataSource,
  createDataSource,
  ingestData,
  getExcelSheets,
  listPortals,
  fetchFromPortal,
  ingestFileUpload,
  getExcelSheetsUpload,
  ApiError,
} from '@/lib/api';
import type { DataSource, DataSourceUpdate, IngestResponse, PortalAdapterInfo } from '@/lib/types';

import { ImportModeTabs, ImportPanel, type ImportMode } from './data-sources-import-panel';
import { PortalPanel } from './data-sources-portal-panel';
import { RegisterPanel } from './data-sources-register-panel';
import type { ErrorStateValue, SheetInfo } from './data-sources-types';

/**
 * The data sources tab.
 *
 * The sources are a list, so the tab is a ledger: every row is a source with
 * its kind, its listings and its last sync. The portals get their own ledger
 * below it - a portal that is not configured is a different thing from a
 * source, and the two are read separately.
 */
export function DataSourcesView() {
  const t = useTranslations('pages.admin.dataSources');
  const tLedger = useTranslations('pages.admin.dataSources.ledger');
  const tCommon = useTranslations('common');

  // What this deployment can read. The backend says it, so the panel never
  // offers a file the deployment would refuse.
  //
  // Until the backend has answered, the panel promises no format at all:
  // the import stays available, the formats are not named, and the server
  // answers for the rest. A public endpoint that hiccups must not take the
  // import away from the operator.
  const { capabilities } = useCapabilities();
  const readableFormats = capabilities?.ingest?.formats ?? [];
  const formatsNamed = readableFormats.length > 0;
  // The deployment answered about the formats. When it answered that it
  // reads none at all, the import chain is broken in that deployment and
  // the picker is not offered; when it did not answer, the import stays
  // and the panel promises no format.
  const formatsAnswered = capabilities?.ingest !== undefined;
  const deploymentReadsNothing = formatsAnswered && !formatsNamed;
  const fileImportOffered = !deploymentReadsNothing;
  // What the deployment says about the register. The source is offered
  // whatever the answer is - registering the source is how the register
  // gets into the deployment - and the panel says what the deployment holds
  // today, so the operator knows what a sync will find.
  const registerAnswer = capabilities?.ingest?.register;
  const registerAnswerKnown = typeof registerAnswer === 'boolean';
  const registerNote = registerAnswerKnown
    ? registerAnswer
      ? 'holdsIt'
      : 'holdsNone'
    : 'unknownAnswer';

  const [sources, setSources] = useState<DataSource[]>([]);
  const [loadingSources, setLoadingSources] = useState(true);
  const [syncingIds, setSyncingIds] = useState<Set<string>>(new Set());

  const [panelOpen, setPanelOpen] = useState(false);
  const [error, setError] = useState<ErrorStateValue | null>(null);
  const [result, setResult] = useState<IngestResponse | null>(null);

  const [deleteSource, setDeleteSource] = useState<DataSource | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const [editSource, setEditSource] = useState<DataSource | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  const [importMode, setImportMode] = useState<ImportMode>('url');
  // The mode that is open. The file import is not offered when the
  // deployment reads no format at all, so the panel opens on the register
  // - the source that is always offered - instead of on a mode that has
  // no form.
  const openMode: ImportMode =
    !fileImportOffered && (importMode === 'url' || importMode === 'file')
      ? 'register'
      : importMode;
  const [fileUrl, setFileUrl] = useState<string>('');
  const [sourceName, setSourceName] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [registerCity, setRegisterCity] = useState<string>('');
  const [registerSourceName, setRegisterSourceName] = useState<string>('');
  // The name of the source the panel registered last, so the operator sees
  // that the register took it.
  const [registeredName, setRegisteredName] = useState<string>('');

  const [loadingSheets, setLoadingSheets] = useState(false);
  const [sheets, setSheets] = useState<SheetInfo[]>([]);
  const [selectedSheet, setSelectedSheet] = useState<string>('');
  const [headerRow, setHeaderRow] = useState<number>(0);

  const [uploadFile, setUploadFile] = useState<File | null>(null);

  const [portals, setPortals] = useState<PortalAdapterInfo[]>([]);
  const [loadingPortals, setLoadingPortals] = useState(true);
  const [selectedPortal, setSelectedPortal] = useState<string>('');
  const [portalCity, setPortalCity] = useState<string>('');
  const [portalMinPrice, setPortalMinPrice] = useState<string>('');
  const [portalMaxPrice, setPortalMaxPrice] = useState<string>('');
  const [portalMinRooms, setPortalMinRooms] = useState<string>('');
  const [portalMaxRooms, setPortalMaxRooms] = useState<string>('');
  const [portalPropertyType, setPortalPropertyType] = useState<string>('');
  const [portalListingType, setPortalListingType] = useState<string>('rent');
  const [portalLimit, setPortalLimit] = useState<number>(50);

  // The reference point for "how long ago". It is measured in an effect, not
  // during render: the clock is impure, and a relative time computed against
  // an unmetered clock is a wrong number.
  const [now, setNow] = useState<number | null>(null);

  const loadDataSources = useCallback(async () => {
    try {
      setLoadingSources(true);
      const response = await listDataSources();
      setSources(response.sources);
    } catch (e) {
      console.error('Failed to load data sources:', e);
    } finally {
      setLoadingSources(false);
    }
  }, []);

  useEffect(() => {
    listPortals()
      .then((data) => {
        setPortals(data.adapters);
        if (data.adapters.length > 0) {
          setSelectedPortal(data.adapters[0].name);
        }
      })
      .catch((e) => {
        console.error('Failed to load portals:', e);
      })
      .finally(() => {
        setLoadingPortals(false);
      });
  }, []);

  useEffect(() => {
    loadDataSources();
  }, [loadDataSources]);

  useEffect(() => {
    const update = () => setNow(Date.now());
    update();
    const interval = setInterval(update, 60000);
    return () => clearInterval(interval);
  }, []);

  const extractErrorState = (err: unknown): ErrorStateValue => {
    let message = t('errors.unknown');
    let requestId: string | undefined = undefined;

    if (err instanceof ApiError) {
      message = err.message;
      requestId = err.request_id;
    } else if (err instanceof Error) {
      message = err.message;
    } else {
      message = String(err);
    }

    return { message, requestId };
  };

  const handleSync = async (id: string) => {
    setSyncingIds((prev) => new Set(prev).add(id));
    setError(null);

    try {
      await syncDataSource(id);
      setTimeout(() => {
        loadDataSources();
      }, 1000);
    } catch (e) {
      setError(extractErrorState(e));
    } finally {
      setSyncingIds((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
    }
  };

  const handleSaveEdit = async (id: string, data: DataSourceUpdate) => {
    setIsSaving(true);
    setError(null);
    try {
      await updateDataSource(id, data);
      setEditSource(null);
      loadDataSources();
    } catch (e) {
      setError(extractErrorState(e));
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteConfirm = async (id: string) => {
    setIsDeleting(true);
    setError(null);
    try {
      await deleteDataSource(id, true);
      setDeleteSource(null);
      loadDataSources();
    } catch (e) {
      setError(extractErrorState(e));
    } finally {
      setIsDeleting(false);
    }
  };

  const isExcelFile = (url: string): boolean => {
    const lowerUrl = url.toLowerCase();
    return lowerUrl.endsWith('.xlsx') || lowerUrl.endsWith('.xls') || lowerUrl.endsWith('.ods');
  };

  const isExcelFileObj = (file: File | null): boolean => {
    if (!file) return false;
    const name = file.name.toLowerCase();
    return name.endsWith('.xlsx') || name.endsWith('.xls') || name.endsWith('.ods');
  };

  const onLoadSheets = async () => {
    const url = fileUrl.trim();
    if (!url) {
      setError({ message: t('errors.urlRequired') });
      return;
    }

    if (!isExcelFile(url)) {
      setError({ message: t('errors.urlMustBeExcel') });
      return;
    }

    setLoadingSheets(true);
    setError(null);
    setSheets([]);

    try {
      const res = await getExcelSheets({ file_url: url });
      setSheets(
        res.sheet_names.map((name) => ({ name, rowCount: res.row_count[name] || 0 }))
      );
      if (res.default_sheet) {
        setSelectedSheet(res.default_sheet);
      }
    } catch (e) {
      setError(extractErrorState(e));
    } finally {
      setLoadingSheets(false);
    }
  };

  const onLoadSheetsUpload = async () => {
    if (!uploadFile) {
      setError({ message: t('errors.fileRequired') });
      return;
    }

    if (!isExcelFileObj(uploadFile)) {
      setError({ message: t('errors.fileMustBeExcel') });
      return;
    }

    setLoadingSheets(true);
    setError(null);
    setSheets([]);

    try {
      const res = await getExcelSheetsUpload(uploadFile);
      setSheets(
        res.sheet_names.map((name) => ({ name, rowCount: res.row_count[name] || 0 }))
      );
      if (res.default_sheet) {
        setSelectedSheet(res.default_sheet);
      }
    } catch (e) {
      setError(extractErrorState(e));
    } finally {
      setLoadingSheets(false);
    }
  };

  const onIngest = async () => {
    if (openMode === 'file') {
      if (!uploadFile) {
        setError({ message: t('errors.fileToUpload') });
        return;
      }

      setLoading(true);
      setError(null);
      setResult(null);

      try {
        const res = await ingestFileUpload(uploadFile, {
          sheet_name: isExcelFileObj(uploadFile) ? selectedSheet || undefined : undefined,
          header_row: headerRow,
          source_name: sourceName.trim() || undefined,
        });
        setResult(res);
        loadDataSources();
      } catch (e) {
        setError(extractErrorState(e));
      } finally {
        setLoading(false);
      }
      return;
    }

    const url = fileUrl.trim();
    if (!url) {
      setError({ message: t('errors.urlMissing') });
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const request = {
        file_urls: [url],
        sheet_name: isExcelFile(url) ? selectedSheet || undefined : undefined,
        header_row: headerRow,
        source_name: sourceName.trim() || undefined,
      };
      const res = await ingestData(request);
      setResult(res);
      loadDataSources();
    } catch (e) {
      setError(extractErrorState(e));
    } finally {
      setLoading(false);
    }
  };

  const onFetchFromPortal = async () => {
    if (!selectedPortal) {
      setError({ message: t('errors.portalRequired') });
      return;
    }

    if (!portalCity.trim()) {
      setError({ message: t('errors.cityRequired') });
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const request = {
        portal: selectedPortal,
        city: portalCity.trim(),
        min_price: portalMinPrice ? parseFloat(portalMinPrice) : undefined,
        max_price: portalMaxPrice ? parseFloat(portalMaxPrice) : undefined,
        min_rooms: portalMinRooms ? parseFloat(portalMinRooms) : undefined,
        max_rooms: portalMaxRooms ? parseFloat(portalMaxRooms) : undefined,
        property_type: portalPropertyType || undefined,
        listing_type: portalListingType,
        limit: portalLimit,
        source_name: sourceName.trim() || undefined,
      };
      const res = await fetchFromPortal(request);
      setResult({
        message: res.message,
        properties_processed: res.properties_processed,
        errors: res.errors,
        source_type: res.source_type,
        source_name: res.source_name,
      });
      loadDataSources();
    } catch (e) {
      setError(extractErrorState(e));
    } finally {
      setLoading(false);
    }
  };

  /**
   * Register the official price register as a source.
   *
   * The register is not fetched here: the source is registered, and its sync
   * reads the register for the city the source names. The name the operator
   * typed is the name of the source; without one, the source is named after
   * the city it reads.
   */
  const onRegisterSource = async () => {
    const city = registerCity.trim();
    if (!city) {
      setError({ message: t('errors.cityRequired') });
      return;
    }

    setLoading(true);
    setError(null);

    const name = registerSourceName.trim() || t('register.defaultName', { city });

    try {
      await createDataSource({
        name,
        source_type: 'register',
        config: { city },
      });
      await loadDataSources();
      setRegisteredName(name);
      setRegisterCity('');
      setRegisterSourceName('');
    } catch (e) {
      setError(extractErrorState(e));
    } finally {
      setLoading(false);
    }
  };

  const onModeChange = (mode: ImportMode) => {
    setImportMode(mode);
    setSheets([]);
    setSelectedSheet('');
    // The register keeps its own city and its own name: a name
    // typed for a file import is not the name of a register.
    // Clicking the mode that is already open changes nothing.
    if (mode !== openMode) {
      setRegisterCity('');
      setRegisterSourceName('');
      setRegisteredName('');
    }
  };

  return (
    <>
      <SectionHeader
        title={tLedger('title')}
        description={t('description')}
        actions={
          <Button size="sm" onClick={() => setPanelOpen((open) => !open)} aria-pressed={panelOpen}>
            <Upload className="mr-2 size-4" aria-hidden="true" />
            {t('tabs.import')}
          </Button>
        }
      />

      {error ? (
        <ErrorState
          title={tCommon('error')}
          description={
            error.requestId ? `${error.message} · ${t('requestId', { id: error.requestId })}` : error.message
          }
          action={
            <button
              type="button"
              onClick={() => setError(null)}
              className="text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
              aria-label={tCommon('close')}
            >
              <X className="size-4" aria-hidden="true" />
            </button>
          }
        />
      ) : null}

      {result ? (
        <div className="flex items-start gap-3 border-t border-success py-3">
          <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
          <div className="min-w-0 flex-1">
            <p className="m-0 text-app text-foreground">{result.message}</p>
            <MonoAnnotation className="mt-0.5 block">
              {t('result.propertiesProcessed', { count: result.properties_processed })}
            </MonoAnnotation>
            {result.source_name ? (
              <MonoAnnotation className="mt-0.5 block">
                {t('result.sourceName', { name: result.source_name })}
              </MonoAnnotation>
            ) : null}
            {result.data_source_name ? (
              <MonoAnnotation className="mt-0.5 block">
                {t('result.dataSourceCreated', { name: result.data_source_name })}
              </MonoAnnotation>
            ) : null}
            {result.data_source_error ? (
              <MonoAnnotation className="mt-0.5 block">
                {t('result.dataSourceFailed', { reason: result.data_source_error })}
              </MonoAnnotation>
            ) : null}
          </div>
          <button
            type="button"
            onClick={() => setResult(null)}
            className="text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
            aria-label={tCommon('close')}
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>
      ) : null}

      {panelOpen ? (
        <Card className="flex flex-col gap-4 p-4">
          <ImportModeTabs
            openMode={openMode}
            fileImportOffered={fileImportOffered}
            onModeChange={onModeChange}
          />

          {openMode === 'url' || openMode === 'file' ? (
            <ImportPanel
              openMode={openMode}
              fileUrl={fileUrl}
              onFileUrlChange={setFileUrl}
              uploadFile={uploadFile}
              onUploadFileChange={(file) => {
                setUploadFile(file);
                setSheets([]);
                setSelectedSheet('');
              }}
              sourceName={sourceName}
              onSourceNameChange={setSourceName}
              sheets={sheets}
              selectedSheet={selectedSheet}
              onSelectedSheetChange={setSelectedSheet}
              headerRow={headerRow}
              onHeaderRowChange={setHeaderRow}
              loading={loading}
              loadingSheets={loadingSheets}
              formatsNamed={formatsNamed}
              readableFormats={readableFormats}
              isExcelFile={isExcelFile}
              isExcelFileObj={isExcelFileObj}
              onLoadSheets={onLoadSheets}
              onLoadSheetsUpload={onLoadSheetsUpload}
              onIngest={onIngest}
            />
          ) : null}

          {openMode === 'portal' ? (
            <PortalPanel
              loadingPortals={loadingPortals}
              portals={portals}
              selectedPortal={selectedPortal}
              onSelectedPortalChange={setSelectedPortal}
              portalCity={portalCity}
              onPortalCityChange={setPortalCity}
              portalMinPrice={portalMinPrice}
              onPortalMinPriceChange={setPortalMinPrice}
              portalMaxPrice={portalMaxPrice}
              onPortalMaxPriceChange={setPortalMaxPrice}
              portalMinRooms={portalMinRooms}
              onPortalMinRoomsChange={setPortalMinRooms}
              portalMaxRooms={portalMaxRooms}
              onPortalMaxRoomsChange={setPortalMaxRooms}
              portalPropertyType={portalPropertyType}
              onPortalPropertyTypeChange={setPortalPropertyType}
              portalListingType={portalListingType}
              onPortalListingTypeChange={setPortalListingType}
              portalLimit={portalLimit}
              onPortalLimitChange={setPortalLimit}
              sourceName={sourceName}
              onSourceNameChange={setSourceName}
              loading={loading}
              onFetchFromPortal={onFetchFromPortal}
            />
          ) : null}

          {openMode === 'register' ? (
            <RegisterPanel
              registerCity={registerCity}
              onRegisterCityChange={setRegisterCity}
              registerSourceName={registerSourceName}
              onRegisterSourceNameChange={setRegisterSourceName}
              registerNote={registerNote}
              registeredName={registeredName}
              loading={loading}
              onRegisterSource={onRegisterSource}
            />
          ) : null}
        </Card>
      ) : null}

      {loadingSources ? (
        <LoadingState rows={3} />
      ) : (
        <SourceLedger
          sources={sources}
          now={now}
          syncingIds={syncingIds}
          onSync={(source) => handleSync(source.id)}
          onEdit={setEditSource}
          onDelete={setDeleteSource}
        />
      )}

      <p className="m-0 max-w-2xl text-annot text-muted-foreground">{tLedger('note')}</p>

      <section className="flex flex-col gap-2">
        <h2 className="m-0 text-app font-semibold text-foreground">{tLedger('portals.title')}</h2>
        <PortalLedger adapters={portals} sources={sources} />
      </section>

      <DeleteConfirmDialog
        source={deleteSource}
        isOpen={!!deleteSource}
        onClose={() => setDeleteSource(null)}
        onConfirm={handleDeleteConfirm}
        isDeleting={isDeleting}
      />

      <EditDataSourceDialog
        key={editSource?.id}
        source={editSource}
        isOpen={!!editSource}
        onClose={() => setEditSource(null)}
        onSave={handleSaveEdit}
        isSaving={isSaving}
      />
    </>
  );
}
