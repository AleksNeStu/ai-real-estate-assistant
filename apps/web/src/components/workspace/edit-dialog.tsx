'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Modal } from '@/components/ui/modal';
import { updateOwnProperty } from '@/lib/api';
import type { AgentProperty, AgentPropertyUpdate } from '@/lib/types';

import { FailureNote, useFailure } from './failure';
import { CURRENCIES, FIELD_CLASS } from './fields';

const TEXTS = { title: 300, city: 120, district: 120, address: 300 } as const;
const NUMBERS = {
  price: { min: 0 },
  area_sqm: { min: 1 },
  rooms: { min: 0, max: 50 },
  floor: { min: -5, max: 200 },
} as const;

type TextName = keyof typeof TEXTS;
type NumberName = keyof typeof NUMBERS;

/** Only what the agent changed is sent: a fact they did not touch stays as it is. */
export function changesOf(form: FormData, property: AgentProperty): AgentPropertyUpdate {
  const change: Record<string, string | number | null> = {};
  const before = property as unknown as Record<string, unknown>;
  const names = [...Object.keys(TEXTS), 'description', 'listing_type', 'currency'];
  for (const name of names) {
    const value = String(form.get(name) ?? '').trim() || null;
    if (value !== (before[name] ?? null)) change[name] = value;
  }
  for (const name of Object.keys(NUMBERS)) {
    const text = String(form.get(name) ?? '').trim();
    const value = text === '' ? null : Number(text);
    if (value !== (before[name] ?? null)) change[name] = value;
  }
  return change as AgentPropertyUpdate;
}

export function EditDialog({
  property,
  onClose,
  onSaved,
}: {
  property: AgentProperty;
  onClose: () => void;
  onSaved: (property: AgentProperty) => void;
}) {
  const t = useTranslations('workspace.edit');
  const tFields = useTranslations('workspace.fields');
  const tCommon = useTranslations('common');
  const failure = useFailure();
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const change = changesOf(new FormData(event.currentTarget), property);
    if (!Object.keys(change).length) return onClose();
    setBusy(true);
    setFailed(null);
    try {
      onSaved(await updateOwnProperty(property.id, change));
    } catch (error) {
      setFailed(failure(error));
      setBusy(false);
    }
  };

  const text = (name: TextName) => (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`edit-${name}`}>{tFields(name)}</Label>
      <Input
        id={`edit-${name}`}
        name={name}
        defaultValue={property[name] ?? ''}
        maxLength={TEXTS[name]}
        required={name === 'city'}
        disabled={busy}
      />
    </div>
  );
  const number = (name: NumberName) => (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`edit-${name}`}>{tFields(name)}</Label>
      <Input
        id={`edit-${name}`}
        name={name}
        type="number"
        inputMode="decimal"
        step="any"
        {...NUMBERS[name]}
        defaultValue={property[name] ?? ''}
        disabled={busy}
      />
    </div>
  );

  return (
    <Modal open onClose={onClose} title={t('title')} closeLabel={tCommon('close')}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        {text('title')}
        <div className="grid grid-cols-2 gap-3">
          {number('price')}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="edit-currency">{tFields('currency')}</Label>
            <select
              id="edit-currency"
              name="currency"
              className={FIELD_CLASS}
              defaultValue={property.currency ?? ''}
              disabled={busy}
            >
              <option value="">{tFields('notStated')}</option>
              {CURRENCIES.map((currency) => (
                <option key={currency}>{currency}</option>
              ))}
            </select>
          </div>
          {number('area_sqm')}
          {number('rooms')}
          {number('floor')}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="edit-listing_type">{tFields('listing_type')}</Label>
            <select
              id="edit-listing_type"
              name="listing_type"
              className={FIELD_CLASS}
              defaultValue={property.listing_type ?? 'sale'}
              disabled={busy}
            >
              {['sale', 'rent', 'room', 'sublease'].map((kind) => (
                <option key={kind} value={kind}>
                  {tFields(`kinds.${kind}`)}
                </option>
              ))}
            </select>
          </div>
          {text('city')}
          {text('district')}
        </div>
        {text('address')}
        <p className="m-0 text-label text-muted-foreground">{t('addressHint')}</p>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="edit-description">{tFields('description')}</Label>
          <textarea
            id="edit-description"
            name="description"
            rows={4}
            maxLength={5000}
            defaultValue={property.description ?? ''}
            className={`${FIELD_CLASS} h-auto py-2`}
            disabled={busy}
          />
        </div>
        <FailureNote>{failed}</FailureNote>
        <Button type="submit" disabled={busy} className="self-start">
          {busy ? tCommon('saving') : tCommon('save')}
        </Button>
      </form>
    </Modal>
  );
}
