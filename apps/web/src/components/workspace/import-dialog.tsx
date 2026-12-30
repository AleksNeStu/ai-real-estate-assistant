'use client';

import { useRef, useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Modal } from '@/components/ui/modal';
import { ApiError, importOwnProperties, previewSheet } from '@/lib/api';
import { openArchive, type ListingsArchive } from '@/lib/listings-archive';
import type { SheetAnswers, SheetImportResponse, SheetPreview, SheetRowError } from '@/lib/types';

import { FailureNote } from './failure';
import { Choice, CURRENCIES, Field, PROPERTY_TYPES } from './fields';
import { ImportColumns } from './import-columns';
import { restorePhotos } from './restore-photos';

/** Why a whole file was refused, as the API names it. */
const REFUSALS = new Set([
  'format',
  'too_large',
  'too_many_rows',
  'empty',
  'no_city_column',
  'unreadable',
  'mapping',
  'account_full',
]);

/** Several columns are named in a row. The sheet is read again after the last one. */
const PAUSE = 300;

const LARGEST = 20 * 1024 * 1024;

const NO_ANSWER: SheetAnswers = { listing_type: 'sale', property_type: '', currency: 'PLN' };

/**
 * A sheet comes in, in two steps. First the agent sees what each column is read as,
 * how many listings are new, and each row that would not come in with the number the
 * sheet itself shows. Nothing is written until they press the button.
 */
export function ImportDialog({
  open,
  onClose,
  onImported,
}: {
  open: boolean;
  onClose: () => void;
  onImported: () => void;
}) {
  const t = useTranslations('workspace.import');
  const tFields = useTranslations('workspace.fields');
  const tCommon = useTranslations('common');
  const [file, setFile] = useState<File | null>(null);
  // The sheet above came out of it. Its photos follow the listings.
  const [archive, setArchive] = useState<ListingsArchive | null>(null);
  const [photos, setPhotos] = useState<{ added: number; lost: number } | null>(null);
  const [sending, setSending] = useState<{ number: number; all: number } | null>(null);
  const [answers, setAnswers] = useState(NO_ANSWER);
  const [preview, setPreview] = useState<SheetPreview | null>(null);
  const [update, setUpdate] = useState(false);
  const [result, setResult] = useState<SheetImportResponse | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState<'reading' | 'importing' | null>(null);
  // An answer to an earlier question does not overwrite the one to the last.
  const asked = useRef(0);

  const explain = (error: unknown) => {
    const code = error instanceof ApiError ? error.code : undefined;
    setFailed(code && REFUSALS.has(code) ? t(`refused.${code}`) : error);
  };

  const look = async (sheet: File, told: SheetAnswers, pause = 0) => {
    const question = ++asked.current;
    setBusy('reading');
    setFailed(null);
    await new Promise((done) => setTimeout(done, pause));
    if (question !== asked.current) return;
    try {
      const seen = await previewSheet(sheet, told);
      if (question === asked.current) setPreview(seen);
    } catch (error) {
      if (question !== asked.current) return;
      setPreview(null);
      explain(error);
    } finally {
      if (question === asked.current) setBusy(null);
    }
  };

  const start = () => {
    asked.current += 1;
    setFile(null);
    setArchive(null);
    setPhotos(null);
    setSending(null);
    setAnswers(NO_ANSWER);
    setPreview(null);
    setUpdate(false);
    setResult(null);
    setFailed(null);
    setBusy(null);
  };

  const close = () => {
    start();
    onClose();
  };

  const choose = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const chosen = event.target.files?.[0] ?? null;
    const question = ++asked.current;
    // The columns are those of the file before.
    const told = { ...answers, mapping: undefined };
    setFile(null);
    setArchive(null);
    setAnswers(told);
    setPreview(null);
    setFailed(null);
    setBusy(null);
    if (!chosen) return;
    let sheet = chosen;
    if (/\.zip$/i.test(chosen.name)) {
      const opened = await openArchive(chosen).catch(() => null);
      if (question !== asked.current) return;
      if (!opened) return setFailed(t('refused.unreadable'));
      setArchive(opened);
      sheet = opened.sheet;
    }
    if (sheet.size > LARGEST) return setFailed(t('refused.too_large'));
    setFile(sheet);
    void look(sheet, told);
  };

  const answer = (change: Partial<SheetAnswers>) => {
    const told = { ...answers, ...change };
    setAnswers(told);
    if (file) void look(file, told, PAUSE);
  };

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!file || !preview) return;
    setBusy('importing');
    setFailed(null);
    try {
      const brought = await importOwnProperties(file, answers, update);
      if (archive) {
        const run = asked.current;
        const goOn = () => run === asked.current;
        const restored = await restorePhotos(archive, brought.records, setSending, goOn);
        // Closed meanwhile: the listings are in, and the page shows them.
        if (!goOn()) return onImported();
        setPhotos(restored);
        setSending(null);
      }
      setResult(brought);
      if (brought.imported || brought.updated) onImported();
    } catch (error) {
      explain(error);
    } finally {
      setSending(null);
      setBusy(null);
    }
  };

  // What the agent said counts at once, not when the sheet was read again.
  const { mapping } = answers;
  const columns = preview?.columns.map((column) =>
    mapping ? { ...column, field: mapping[column.index] } : column
  );
  const hasCity = columns?.some((column) => column.field === 'city');
  const inArchive = archive ? [...archive.photos.values()].flat().length : 0;
  const something = preview && (preview.new > 0 || (update && preview.changed > 0));

  return (
    <Modal
      open={open}
      onClose={close}
      title={t('title')}
      closeLabel={tCommon('close')}
      className="max-w-2xl"
    >
      {result ? (
        <div className="flex flex-col gap-4" data-testid="import-result">
          <div role="status" className="flex flex-col gap-1 text-app">
            <p className="m-0 font-medium text-foreground">
              {t('imported', { count: result.imported })}
            </p>
            {result.updated ? (
              <p className="m-0 text-foreground">{t('updated', { count: result.updated })}</p>
            ) : null}
            {photos?.added ? (
              <p className="m-0 text-foreground">{t('photos', { count: photos.added })}</p>
            ) : null}
            {photos?.lost ? (
              <p className="m-0 text-destructive">{t('photosLost', { count: photos.lost })}</p>
            ) : null}
            {result.already_there ? (
              <p className="m-0 text-muted-foreground">
                {t('alreadyThere', { count: result.already_there })}
              </p>
            ) : null}
          </div>
          <Cells title={t('notImported', { count: result.errors.length })} cells={result.errors} />
          <Cells title={t('unclear', { count: result.unclear.length })} cells={result.unclear} />
          {result.ignored_columns.length ? (
            <p className="m-0 break-words text-app text-muted-foreground">
              {t('leftOut', { columns: result.ignored_columns.join(', ') })}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button onClick={close}>{t('done')}</Button>
            <Button variant="outline" onClick={start}>
              {t('another')}
            </Button>
          </div>
        </div>
      ) : (
        <form method="post" onSubmit={submit} className="flex flex-col gap-4">
          <Field id="sheet" label={t('file')} hint={t('hint')}>
            <Input
              id="sheet"
              type="file"
              accept=".csv,.xlsx,.zip"
              disabled={busy === 'importing'}
              aria-describedby="sheet-hint"
              onChange={(event) => void choose(event)}
            />
          </Field>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <Field id="sheet-offer" label={t('kind')}>
              <Choice
                id="sheet-offer"
                value={answers.listing_type}
                options={['sale', 'rent'].map((offer) => [offer, tFields(`kinds.${offer}`)])}
                onChange={(event) => answer({ listing_type: event.target.value })}
              />
            </Field>
            <Field id="sheet-type" label={t('type')}>
              <Choice
                id="sheet-type"
                value={answers.property_type}
                none={tFields('notStated')}
                options={PROPERTY_TYPES.map((type) => [type, tFields(`types.${type}`)])}
                onChange={(event) => answer({ property_type: event.target.value })}
              />
            </Field>
            <Field id="sheet-currency" label={tFields('currency')}>
              <Choice
                id="sheet-currency"
                value={answers.currency}
                options={CURRENCIES.map((currency) => [currency, currency])}
                onChange={(event) => answer({ currency: event.target.value })}
              />
            </Field>
          </div>
          <p className="m-0 text-label text-muted-foreground">{t('kindHint')}</p>

          {preview && columns ? (
            <div className="flex flex-col gap-4" data-testid="import-preview">
              <ImportColumns columns={columns} onTell={(told) => answer({ mapping: told })} />
              {hasCity ? (
                <>
                  <p className="m-0 text-app font-medium text-foreground" role="status">
                    {[
                      t('new', { count: preview.new }),
                      preview.known ? t('known', { count: preview.known }) : null,
                    ]
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                  {inArchive && preview.new ? (
                    <p className="m-0 text-app text-foreground">
                      {t('inArchive', { count: inArchive })}
                    </p>
                  ) : null}
                  {preview.changed ? (
                    <label className="flex items-start gap-3 text-app text-foreground">
                      <input
                        type="checkbox"
                        checked={update}
                        onChange={(event) => setUpdate(event.target.checked)}
                        className="mt-0.5 size-6 shrink-0 accent-[hsl(var(--action))]"
                      />
                      <span>
                        {t('update', { count: preview.changed })}{' '}
                        <span className="text-muted-foreground">{t('updateHint')}</span>
                      </span>
                    </label>
                  ) : null}
                  <Cells
                    title={t('willNot', { count: preview.errors.length })}
                    cells={preview.errors}
                  />
                  <Cells
                    title={t('unclear', { count: preview.unclear.length })}
                    cells={preview.unclear}
                  />
                </>
              ) : (
                <p className="m-0 text-app text-destructive" role="alert">
                  {t('chooseCity')}
                </p>
              )}
            </div>
          ) : null}
          <p className="m-0 text-app text-muted-foreground empty:hidden" role="status">
            {busy === 'reading' ? t('reading') : sending ? t('sending', sending) : null}
          </p>
          <FailureNote error={failed} />
          <Button type="submit" disabled={busy !== null || !something} className="self-start">
            {busy === 'importing' ? t('importing') : t('submit')}
          </Button>
        </form>
      )}
    </Modal>
  );
}

const SHOWN = 10;

/** Cells the sheet has and the listings do not, each with the row the sheet shows. */
function Cells({ title, cells }: { title: string; cells: SheetRowError[] }) {
  const t = useTranslations('workspace.import');
  const tFields = useTranslations('workspace.fields');
  const [all, setAll] = useState(false);

  if (!cells.length) return null;
  return (
    <div className="flex flex-col items-start gap-1.5">
      <p className="m-0 text-app font-medium text-foreground">{title}</p>
      <ul className="m-0 flex list-none flex-col gap-1 p-0 text-app text-muted-foreground">
        {(all ? cells : cells.slice(0, SHOWN)).map((cell) => (
          <li key={`${cell.row}-${cell.field}`}>
            {t('rowError', {
              row: String(cell.row),
              field: tFields(cell.field),
              reason: t(`reasons.${cell.reason}`),
            })}
          </li>
        ))}
      </ul>
      {all || cells.length <= SHOWN ? null : (
        <Button variant="outline" size="sm" onClick={() => setAll(true)}>
          {t('showAll', { count: cells.length })}
        </Button>
      )}
    </div>
  );
}
