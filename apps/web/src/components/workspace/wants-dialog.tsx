'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Modal } from '@/components/ui/modal';
import { setClientWants } from '@/lib/api';
import type { Amenity, Client, ClientWants } from '@/lib/types';

import { FailureNote } from './failure';
import { Choice, CURRENCIES, Field, OFFERS, PROPERTY_TYPES } from './fields';
import { AMENITIES } from './listing-line';

const PLACES = ['cities', 'districts', 'not_districts'] as const;
const NUMBERS = ['min_area', 'max_area', 'min_rooms', 'max_rooms'] as const;

/** What the form says. A field left empty is no limit. */
function wantsOf(form: FormData): ClientWants {
  const number = (name: string) => Number(form.get(name)) || null;
  const names = (name: string) =>
    String(form.get(name) ?? '')
      .split(/[,;\n]/)
      .map((part) => part.trim())
      .filter(Boolean);
  const amenities = (wish: string) => AMENITIES.filter((name) => form.get(name) === wish);
  return {
    listing_type: String(form.get('listing_type')),
    property_types: form.getAll('property_types').map(String),
    max_price: number('max_price'),
    currency: String(form.get('currency')),
    cities: names('cities'),
    districts: names('districts'),
    not_districts: names('not_districts'),
    min_area: number('min_area'),
    max_area: number('max_area'),
    min_rooms: number('min_rooms'),
    max_rooms: number('max_rooms'),
    must: amenities('must'),
    nice: amenities('nice'),
  };
}

/** Ask a client once what they look for, and find it for them from then on. */
export function WantsDialog({
  client,
  onClose,
  onSaved,
}: {
  client: Client;
  onClose: () => void;
  onSaved: () => void;
}) {
  const t = useTranslations('workspace.wants');
  const tFields = useTranslations('workspace.fields');
  const tCommon = useTranslations('common');
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const wants = client.wants;

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const said = wantsOf(new FormData(event.currentTarget));
    const crossed = (low?: number | null, high?: number | null) => low && high && low > high;
    if (crossed(said.min_area, said.max_area) || crossed(said.min_rooms, said.max_rooms)) {
      setFailed(t('crossed'));
      return;
    }
    setBusy(true);
    setFailed(null);
    try {
      await setClientWants(client.id, said);
      onSaved();
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  const wish = (name: Amenity) =>
    wants?.must.includes(name) ? 'must' : wants?.nice.includes(name) ? 'nice' : '';

  return (
    <Modal
      open
      onClose={onClose}
      title={t('title')}
      description={t('hint')}
      closeLabel={tCommon('close')}
    >
      <form method="post" onSubmit={submit} className="flex flex-col gap-4">
        <div className="grid grid-cols-2 gap-3">
          <Field id="wants-offer" label={tFields('listing_type')} className="col-span-2">
            <Choice
              id="wants-offer"
              name="listing_type"
              defaultValue={wants?.listing_type ?? 'sale'}
              options={OFFERS.map((offer) => [offer, tFields(`kinds.${offer}`)] as const)}
              disabled={busy}
            />
          </Field>
          <Field id="wants-price" label={t('max_price')}>
            <Input
              id="wants-price"
              name="max_price"
              type="number"
              inputMode="decimal"
              min={1}
              step="any"
              defaultValue={wants?.max_price ?? ''}
              disabled={busy}
            />
          </Field>
          <Field id="wants-currency" label={tFields('currency')}>
            <Choice
              id="wants-currency"
              name="currency"
              defaultValue={wants?.currency ?? 'PLN'}
              options={CURRENCIES.map((currency) => [currency, currency] as const)}
              disabled={busy}
            />
          </Field>
          {NUMBERS.map((name) => (
            <Field key={name} id={`wants-${name}`} label={t(name)}>
              <Input
                id={`wants-${name}`}
                name={name}
                type="number"
                inputMode="decimal"
                min={1}
                step="any"
                defaultValue={wants?.[name] ?? ''}
                disabled={busy}
              />
            </Field>
          ))}
        </div>
        {PLACES.map((name) => (
          <Field key={name} id={`wants-${name}`} label={t(name)} hint={t(`${name}Hint`)}>
            <Input
              id={`wants-${name}`}
              name={name}
              maxLength={500}
              defaultValue={wants?.[name].join(', ')}
              aria-describedby={`wants-${name}-hint`}
              disabled={busy}
            />
          </Field>
        ))}
        <fieldset className="m-0 flex flex-col gap-1.5 border-0 p-0" disabled={busy}>
          <legend className="p-0 pb-1.5 text-app font-medium text-foreground">
            {tFields('property_type')}
          </legend>
          <div className="flex flex-wrap gap-x-5 gap-y-1">
            {PROPERTY_TYPES.map((type) => (
              <label key={type} className="flex items-center gap-2 py-1 text-app text-foreground">
                <input
                  type="checkbox"
                  name="property_types"
                  value={type}
                  defaultChecked={wants?.property_types.includes(type)}
                  className="size-6 shrink-0 accent-[hsl(var(--action))]"
                />
                {tFields(`types.${type}`)}
              </label>
            ))}
          </div>
          <p className="m-0 text-label text-muted-foreground">{t('typesHint')}</p>
        </fieldset>
        <div className="grid grid-cols-2 gap-3">
          {AMENITIES.map((name) => (
            <Field key={name} id={`wants-${name}`} label={tFields(name)}>
              <Choice
                id={`wants-${name}`}
                name={name}
                none={t('either')}
                defaultValue={wish(name)}
                options={[
                  ['nice', t('nice')],
                  ['must', t('must')],
                ]}
                disabled={busy}
              />
            </Field>
          ))}
        </div>
        <FailureNote error={failed} />
        <Button type="submit" disabled={busy} className="self-start">
          {t('save')}
        </Button>
      </form>
    </Modal>
  );
}
