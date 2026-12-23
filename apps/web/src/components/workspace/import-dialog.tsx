'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Modal } from '@/components/ui/modal';
import { ApiError, importOwnProperties } from '@/lib/api';
import type { SheetImportResponse } from '@/lib/types';

import { FailureNote, useFailure } from './failure';
import { CURRENCIES, FIELD_CLASS } from './fields';

/** Why a whole file was refused, as the API names it. */
const REFUSALS = new Set([
  'format',
  'too_large',
  'too_many_rows',
  'empty',
  'no_city_column',
  'unreadable',
  'account_full',
]);

/**
 * A sheet comes in. The answer accounts for every row: the ones that came in,
 * the ones that were here before, and each one that could not be read with the
 * number the sheet itself shows.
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
  const failure = useFailure();
  const [result, setResult] = useState<SheetImportResponse | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const close = () => {
    setResult(null);
    setFailed(null);
    onClose();
  };

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const file = (event.currentTarget.elements.namedItem('file') as HTMLInputElement).files?.[0];
    if (!file) return;
    setBusy(true);
    setFailed(null);
    try {
      const answer = await importOwnProperties(
        file,
        String(form.get('listing_type')),
        String(form.get('currency'))
      );
      setResult(answer);
      if (answer.imported) onImported();
    } catch (error) {
      const code = error instanceof ApiError ? error.code : undefined;
      setFailed(code && REFUSALS.has(code) ? t(`refused.${code}`) : failure(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={close} title={t('title')} closeLabel={tCommon('close')}>
      {result ? (
        <div className="flex flex-col gap-4" data-testid="import-result">
          <div role="status" className="flex flex-col gap-1 text-app">
            <p className="m-0 font-medium text-foreground">
              {t('imported', { count: result.imported })}
            </p>
            {result.already_there ? (
              <p className="m-0 text-muted-foreground">
                {t('alreadyThere', { count: result.already_there })}
              </p>
            ) : null}
          </div>
          {result.errors.length ? (
            <div className="flex flex-col gap-1.5">
              <p className="m-0 text-app font-medium text-foreground">
                {t('notImported', { count: result.errors.length })}
              </p>
              <ul className="m-0 flex list-none flex-col gap-1 p-0 text-app text-muted-foreground">
                {result.errors.map((error) => (
                  <li key={error.row}>
                    {t('rowError', {
                      row: String(error.row),
                      field: tFields(error.field),
                      reason: t(`reasons.${error.reason}`),
                    })}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {result.ignored_columns.length ? (
            <p className="m-0 break-words text-app text-muted-foreground">
              {t('leftOut', { columns: result.ignored_columns.join(', ') })}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button onClick={close}>{t('done')}</Button>
            <Button variant="outline" onClick={() => setResult(null)}>
              {t('another')}
            </Button>
          </div>
        </div>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="sheet-file">{t('file')}</Label>
            <Input
              id="sheet-file"
              name="file"
              type="file"
              accept=".csv,.xlsx"
              required
              disabled={busy}
              aria-describedby="sheet-hint"
            />
            <p id="sheet-hint" className="m-0 text-label text-muted-foreground">
              {t('hint')}
            </p>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="sheet-kind">{t('kind')}</Label>
              <select id="sheet-kind" name="listing_type" className={FIELD_CLASS} disabled={busy}>
                <option value="sale">{tFields('kinds.sale')}</option>
                <option value="rent">{tFields('kinds.rent')}</option>
              </select>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="sheet-currency">{tFields('currency')}</Label>
              <select id="sheet-currency" name="currency" className={FIELD_CLASS} disabled={busy}>
                {CURRENCIES.map((currency) => (
                  <option key={currency}>{currency}</option>
                ))}
              </select>
            </div>
          </div>
          <p className="m-0 text-label text-muted-foreground">{t('kindHint')}</p>
          <FailureNote>{failed}</FailureNote>
          <Button type="submit" disabled={busy} className="self-start">
            {busy ? t('importing') : t('submit')}
          </Button>
        </form>
      )}
    </Modal>
  );
}
