'use client';

import { useRef, useState } from 'react';
import { useTranslations } from 'next-intl';

import { ExtensionSlot } from '@/components/extension-slot';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Modal } from '@/components/ui/modal';
import { ApiError, createOwnProperty, deleteOwnProperty, updateOwnProperty } from '@/lib/api';
import type {
  AgentProperty,
  AgentPropertyCreate,
  AgentPropertyUpdate,
  ListingPhoto,
} from '@/lib/types';

import { FailureNote } from './failure';
import {
  Choice,
  CURRENCIES,
  ENERGY_CLASSES,
  Field,
  FIELD_CLASS,
  OFFERS,
  PRECISIONS,
  PROPERTY_TYPES,
} from './fields';
import { AMENITIES } from './listing-line';
import { ListingPhotos } from './listing-photos';

const TEXTS = { title: 300, city: 120, district: 120, address: 300, reference: 100 } as const;
const NUMBERS = {
  price: { min: 0 },
  monthly_costs: { min: 0, max: 1_000_000 },
  area_sqm: { min: 1 },
  rooms: { min: 0, max: 50 },
  floor: { min: -5, max: 200 },
  total_floors: { min: 0, max: 200 },
  year_built: { min: 1000, max: 2100, step: 1 },
} as const;
const CHOICES = [
  'property_type',
  'listing_type',
  'currency',
  'energy_rating',
  'location_precision',
  'confirmed_on',
];
const REFUSALS = new Set(['reference_taken', 'account_full']);

/** Only what the agent changed is sent: a fact they did not touch stays as it is. */
export function changesOf(form: FormData, listing: Partial<AgentProperty>): AgentPropertyUpdate {
  const change: Record<string, string | number | boolean | null> = {};
  const before = listing as unknown as Record<string, unknown>;
  const note = (name: string, value: string | number | boolean | null) => {
    if (value !== (before[name] ?? null)) change[name] = value;
  };
  const text = (name: string) => String(form.get(name) ?? '').trim();
  for (const name of [...Object.keys(TEXTS), 'description', ...CHOICES]) {
    note(name, text(name) || null);
  }
  for (const name of Object.keys(NUMBERS))
    note(name, text(name) === '' ? null : Number(text(name)));
  for (const name of AMENITIES) note(name, text(name) === '' ? null : text(name) === 'yes');
  return change as AgentPropertyUpdate;
}

const answerOf = (fact?: boolean | null) =>
  typeof fact === 'boolean' ? (fact ? 'yes' : 'no') : '';

/** The day where the reader is, the way a date field writes it. */
function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

/** A listing written by hand, or one that is corrected. Its photos come once it is saved. */
export function ListingDialog({
  listing,
  onClose,
  onSaved,
  onDeleted,
}: {
  /** Without one it is a new listing. */
  listing?: AgentProperty;
  onClose: () => void;
  onSaved: (listing: AgentProperty) => void;
  onDeleted: (id: string) => void;
}) {
  const t = useTranslations('workspace.edit');
  const tFields = useTranslations('workspace.fields');
  const tCommon = useTranslations('common');
  const [saved, setSaved] = useState(listing);
  const [failed, setFailed] = useState<unknown>(null);
  const [asked, setAsked] = useState(false);
  const [busy, setBusy] = useState(false);
  const confirmed = useRef<HTMLInputElement>(null);
  const isNew = !listing;

  const attempt = async (request: () => Promise<void>) => {
    setBusy(true);
    setFailed(null);
    try {
      await request();
    } catch (error) {
      const code = error instanceof ApiError ? error.code : undefined;
      setFailed(code && REFUSALS.has(code) ? t(code) : error);
    } finally {
      setBusy(false);
    }
  };

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const change = changesOf(new FormData(event.currentTarget), saved ?? {});
    if (saved && !Object.keys(change).length) return onClose();
    void attempt(async () => {
      if (!saved) {
        // The dialog stays: a listing can have photos once there is one.
        const created = await createOwnProperty(change as AgentPropertyCreate);
        setSaved(created);
        onSaved(created);
        return;
      }
      onSaved(await updateOwnProperty(saved.id, change));
      onClose();
    });
  };

  const keepPhotos = (photos: ListingPhoto[]) => {
    if (!saved) return;
    const next = { ...saved, photos };
    setSaved(next);
    onSaved(next);
  };

  const remove = (id: string) =>
    void attempt(async () => {
      await deleteOwnProperty(id);
      onDeleted(id);
      onClose();
    });

  const text = (name: keyof typeof TEXTS, hint?: string) => (
    <Field id={`edit-${name}`} label={tFields(name)} hint={hint}>
      <Input
        id={`edit-${name}`}
        name={name}
        defaultValue={listing?.[name] ?? ''}
        maxLength={TEXTS[name]}
        required={name === 'city'}
        disabled={busy}
      />
    </Field>
  );
  const number = (name: keyof typeof NUMBERS) => (
    <Field id={`edit-${name}`} label={tFields(name)}>
      <Input
        id={`edit-${name}`}
        name={name}
        type="number"
        inputMode="decimal"
        step="any"
        {...NUMBERS[name]}
        defaultValue={listing?.[name] ?? ''}
        disabled={busy}
      />
    </Field>
  );
  const choice = (
    name: string,
    value: string | null | undefined,
    options: Array<[string, string]>,
    { required = false, hint }: { required?: boolean; hint?: string } = {}
  ) => (
    <Field id={`edit-${name}`} label={tFields(name)} hint={hint}>
      <Choice
        id={`edit-${name}`}
        name={name}
        defaultValue={value ?? ''}
        options={options}
        none={required && value ? undefined : tFields('notStated')}
        required={required}
        disabled={busy}
        aria-describedby={hint ? `edit-${name}-hint` : undefined}
      />
    </Field>
  );

  return (
    <Modal
      open
      onClose={onClose}
      title={isNew ? t('addTitle') : t('title')}
      closeLabel={tCommon('close')}
      className="max-w-2xl"
    >
      <div className="flex flex-col gap-6">
        <form method="post" onSubmit={submit} className="flex flex-col gap-4">
          {text('title')}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {choice(
              'property_type',
              listing?.property_type,
              PROPERTY_TYPES.map((type) => [type, tFields(`types.${type}`)]),
              { required: true }
            )}
            {choice(
              'listing_type',
              listing?.listing_type,
              OFFERS.map((offer) => [offer, tFields(`kinds.${offer}`)]),
              { required: true }
            )}
            {number('price')}
            {choice(
              'currency',
              listing ? listing.currency : 'PLN',
              CURRENCIES.map((currency) => [currency, currency])
            )}
            {number('monthly_costs')}
            {number('area_sqm')}
            {number('rooms')}
            {number('floor')}
            {number('total_floors')}
            {number('year_built')}
            {choice(
              'energy_rating',
              listing?.energy_rating,
              ENERGY_CLASSES.map((letter) => [letter, letter])
            )}
            {text('reference')}
          </div>
          <div className="grid grid-cols-2 gap-3">
            {text('city')}
            {text('district')}
          </div>
          {text('address')}
          {choice(
            'location_precision',
            listing?.location_precision,
            PRECISIONS.map((precision) => [precision, tFields(`precisions.${precision}`)]),
            { hint: t('precisionHint') }
          )}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {AMENITIES.map((name) => (
              <Field key={name} id={`edit-${name}`} label={tFields(name)}>
                <Choice
                  id={`edit-${name}`}
                  name={name}
                  defaultValue={answerOf(listing?.[name])}
                  options={[
                    ['yes', tCommon('yes')],
                    ['no', tCommon('no')],
                  ]}
                  none={tFields('notStated')}
                  disabled={busy}
                />
              </Field>
            ))}
          </div>
          <Field id="edit-confirmed_on" label={tFields('confirmed_on')}>
            <div className="flex gap-2">
              <Input
                id="edit-confirmed_on"
                ref={confirmed}
                name="confirmed_on"
                type="date"
                min="2000-01-01"
                max={today()}
                defaultValue={listing?.confirmed_on ?? ''}
                disabled={busy}
              />
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => {
                  if (confirmed.current) confirmed.current.value = today();
                }}
              >
                {t('today')}
              </Button>
            </div>
          </Field>
          <Field id="edit-description" label={tFields('description')}>
            <textarea
              id="edit-description"
              name="description"
              rows={4}
              maxLength={5000}
              defaultValue={listing?.description ?? ''}
              className={`${FIELD_CLASS} h-auto py-2`}
              disabled={busy}
            />
          </Field>
          <FailureNote error={failed} />
          <Button type="submit" disabled={busy} className="self-start">
            {busy ? tCommon('saving') : tCommon('save')}
          </Button>
          {isNew && saved ? (
            <p className="m-0 text-app text-foreground" role="status">
              {t('saved')}
            </p>
          ) : null}
        </form>

        {saved ? (
          <>
            <ListingPhotos listing={saved} onChange={keepPhotos} />
            <ExtensionSlot name="listing" listing={saved} />
            <div className="flex flex-col items-start gap-3 border-t border-border pt-4">
              {asked ? (
                <>
                  <p className="m-0 text-app text-foreground" role="alert">
                    {t('deleteQuestion')}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="destructive" disabled={busy} onClick={() => remove(saved.id)}>
                      {t('deleteYes')}
                    </Button>
                    <Button variant="outline" disabled={busy} onClick={() => setAsked(false)}>
                      {tCommon('cancel')}
                    </Button>
                  </div>
                </>
              ) : (
                <Button variant="outline" disabled={busy} onClick={() => setAsked(true)}>
                  {t('delete')}
                </Button>
              )}
            </div>
          </>
        ) : null}
      </div>
    </Modal>
  );
}
