'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import type { ListingFilters as Filters } from '@/lib/types';

import { Choice, CURRENCIES, ENERGY_CLASSES, Field, OFFERS, PROPERTY_TYPES } from './fields';

/** The filters that narrow a search down. The currency only says what the prices are in. */
export const activeFilters = (filters: Filters) =>
  Object.entries(filters).filter(([name, value]) => value && name !== 'q' && name !== 'currency');

/** What a list of listings is searched with: words, and everything else in a drawer. */
export function ListingFilters({
  id,
  cities,
  onSearch,
}: {
  id: string;
  cities: string[];
  onSearch: (filters: Filters) => void;
}) {
  const t = useTranslations('workspace.filters');
  const tListings = useTranslations('workspace.listings');
  const tFields = useTranslations('workspace.fields');
  const tCommon = useTranslations('common');
  const [active, setActive] = useState(0);

  const search = (form: HTMLFormElement) => {
    const filters: Record<string, string> = {};
    for (const [name, value] of new FormData(form)) {
      if (String(value).trim()) filters[name] = String(value).trim();
    }
    setActive(activeFilters(filters).length);
    onSearch(filters);
  };

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    search(event.currentTarget);
  };

  const clear = (event: React.MouseEvent<HTMLButtonElement>) => {
    const form = event.currentTarget.form;
    if (!form) return;
    form.reset();
    search(form);
  };

  const choice = (name: string, label: string, options: Array<[string, string]>) => (
    <Field id={`${id}-${name}`} label={label}>
      <Choice id={`${id}-${name}`} name={name} options={options} none={t('any')} />
    </Field>
  );
  const number = (
    name: 'min_price' | 'max_price' | 'min_area' | 'max_area' | 'min_rooms' | 'max_rooms'
  ) => (
    <Field id={`${id}-${name}`} label={t(name)}>
      <Input
        id={`${id}-${name}`}
        name={name}
        type="number"
        inputMode="decimal"
        min={0}
        step="any"
      />
    </Field>
  );

  return (
    <form method="post" onSubmit={submit} className="flex flex-col gap-2" role="search">
      <div className="flex gap-2">
        <Label htmlFor={`${id}-q`} className="sr-only">
          {tListings('search')}
        </Label>
        <Input
          id={`${id}-q`}
          name="q"
          type="search"
          maxLength={100}
          placeholder={tListings('search')}
        />
        <Button type="submit" variant="outline">
          {tCommon('search')}
        </Button>
      </div>
      <details>
        <summary className="w-fit cursor-pointer py-2.5 text-app font-medium text-foreground focus-visible:outline-2 focus-visible:outline-ring">
          {active ? t('active', { count: active }) : t('title')}
        </summary>
        <div className="flex flex-col gap-3 border-b border-border pb-4 pt-1">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {choice(
              'listing_type',
              tFields('listing_type'),
              OFFERS.map((offer) => [offer, tFields(`kinds.${offer}`)])
            )}
            {choice(
              'property_type',
              tFields('property_type'),
              PROPERTY_TYPES.map((type) => [type, tFields(`types.${type}`)])
            )}
            {choice(
              'city',
              tFields('city'),
              cities.map((city) => [city, city])
            )}
            <Field id={`${id}-currency`} label={t('currency')}>
              <Choice
                id={`${id}-currency`}
                name="currency"
                options={CURRENCIES.map((currency) => [currency, currency])}
              />
            </Field>
            {number('min_price')}
            {number('max_price')}
            {number('min_area')}
            {number('max_area')}
            {number('min_rooms')}
            {number('max_rooms')}
            {choice(
              'energy_rating',
              tFields('energy_rating'),
              ENERGY_CLASSES.map((letter) => [letter, letter])
            )}
            {choice('has_photos', t('photos'), [
              ['true', t('withPhotos')],
              ['false', t('withoutPhotos')],
            ])}
          </div>
          <p className="m-0 text-label text-muted-foreground">{t('hint')}</p>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" variant="outline">
              {tCommon('search')}
            </Button>
            <Button variant="ghost" onClick={clear}>
              {tCommon('clear')}
            </Button>
          </div>
        </div>
      </details>
    </form>
  );
}
