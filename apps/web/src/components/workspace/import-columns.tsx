'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import type { SheetColumn } from '@/lib/types';

import { Choice } from './fields';

/** Every fact a column can hold, in the order the form asks for them. */
export const SHEET_FIELDS = [
  'reference',
  'title',
  'city',
  'district',
  'address',
  'location_precision',
  'property_type',
  'listing_type',
  'price',
  'currency',
  'monthly_costs',
  'area_sqm',
  'rooms',
  'floor',
  'total_floors',
  'year_built',
  'energy_rating',
  'has_elevator',
  'has_balcony',
  'has_garage',
  'has_parking',
  'has_garden',
  'is_furnished',
  'confirmed_on',
  'description',
  'record_key',
];

/**
 * What each column of the sheet is read as, with a few of its cells. It is closed
 * while the sheet was understood: most sheets are.
 */
export function ImportColumns({
  columns,
  onTell,
}: {
  columns: SheetColumn[];
  onTell: (mapping: Record<number, string | null>) => void;
}) {
  const t = useTranslations('workspace.import');
  const tFields = useTranslations('workspace.fields');
  const [open, setOpen] = useState(!columns.some((column) => column.field === 'city'));

  const known = columns.filter((column) => column.field);
  const leftOut = columns.filter((column) => !column.field);

  const tell = (index: number, field: string | null) =>
    onTell(
      Object.fromEntries(
        columns.map((column) => [
          column.index,
          // A fact is in one column. Whoever has it now gives it up.
          column.index === index ? field : column.field === field ? null : (column.field ?? null),
        ])
      )
    );

  return (
    <div className="flex flex-col gap-1.5">
      <details open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary className="w-fit cursor-pointer py-2.5 text-app font-medium text-foreground focus-visible:outline-2 focus-visible:outline-ring">
          {t('columns', { known: known.length, all: columns.length })}
        </summary>
        <p className="m-0 mb-2 text-label text-muted-foreground">{t('columnsHint')}</p>
        <ul className="m-0 list-none border-t border-border p-0">
          {columns.map((column) => (
            <li
              key={column.index}
              className="grid gap-x-4 gap-y-1.5 border-b border-border py-2 sm:grid-cols-2 sm:items-center"
              data-testid="sheet-column"
            >
              <div className="min-w-0">
                <span className="block break-words text-app font-medium text-foreground">
                  {column.header}
                </span>
                <span className="block break-words text-label text-muted-foreground">
                  {column.samples.join(' · ')}
                </span>
              </div>
              <Choice
                value={column.field ?? ''}
                none={t('leaveOut')}
                options={SHEET_FIELDS.map((field) => [field, tFields(field)])}
                onChange={(event) => tell(column.index, event.target.value || null)}
                aria-label={t('holds', { column: column.header })}
              />
            </li>
          ))}
        </ul>
      </details>
      {leftOut.length && !open ? (
        <p className="m-0 break-words text-label text-muted-foreground">
          {t('leftOut', { columns: leftOut.map((column) => column.header).join(', ') })}
        </p>
      ) : null}
    </div>
  );
}
