'use client';

import type { ReactNode } from 'react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';

import { formatPrice, priceCurrency, resolveLocale } from '@/lib/format';
import { writtenAddress } from './place-name';
import { confidenceLabel } from './register-valuation';
import { ValuationNotes } from './valuation-notes';
import type { PlaceFigures } from '@/lib/api/places';

/**
 * What the register says about a place.
 *
 * A place has no flat to price, so there is no estimate here: there is the
 * price a square metre costs there, the registered sales that figure is
 * measured on, the period those sales cover and the sales themselves. The
 * number is loud and everything that made it is quiet - how many sales it
 * rests on and the period they cover - so a reader who wants to know whether
 * to believe it can read all of it without leaving the page.
 */
export interface PlaceFiguresProps {
  figures: PlaceFigures;
  locale: string;
  className?: string;
}

/** Two days, each of them on one line. */
function Period({ first, last }: { first: string; last: string }) {
  return (
    <>
      <span className="whitespace-nowrap">{first} →</span>{' '}
      <span className="whitespace-nowrap">{last}</span>
    </>
  );
}

interface Row {
  key: string;
  name: ReactNode;
  href?: string;
  median: number;
  sales: number;
}

export function PlaceFiguresView({ figures, locale, className }: PlaceFiguresProps) {
  const t = useTranslations('pages.place');
  const tValuation = useTranslations('pages.valuation');
  const currency = priceCurrency(figures.currency);
  const number = new Intl.NumberFormat(resolveLocale(locale));

  const facts: { label: string; value: ReactNode }[] = [
    {
      label: t('registered'),
      value:
        figures.registered_count != null
          ? t('registeredCount', { count: figures.registered_count })
          : '—',
    },
    {
      label: t('sample'),
      value: t('sampleCount', { count: figures.sample_size }),
    },
    {
      label: t('period'),
      value:
        figures.period_start && figures.period_end ? (
          <Period first={figures.period_start} last={figures.period_end} />
        ) : (
          '—'
        ),
    },
    { label: t('region'), value: figures.region },
    { label: t('confidence'), value: confidenceLabel(figures.confidence, tValuation) },
  ];

  const sizeName = (from: number, to: number | null) => {
    if (to === null) return t('sizeOver', { from });
    return from ? t('sizeBetween', { from, to }) : t('sizeUnder', { to });
  };

  const tables: { title: string; first: string; rows: Row[] }[] = [
    {
      title: t('towns'),
      first: t('town'),
      rows: figures.towns.map((town) => ({
        key: town.name,
        name: town.name,
        href: town.slug ? `/${locale}/valuation/${town.slug}` : undefined,
        median: town.median_price_per_sqm,
        sales: town.sales,
      })),
    },
    {
      title: t('bySize'),
      first: t('size'),
      rows: figures.by_size.map((size) => ({
        key: String(size.area_from),
        name: sizeName(size.area_from, size.area_to),
        median: size.median_price_per_sqm,
        sales: size.sales,
      })),
    },
    {
      title: t('byYear'),
      first: t('period'),
      rows: figures.by_year.map((year) => ({
        key: year.first_day,
        name: <Period first={year.first_day} last={year.last_day} />,
        median: year.median_price_per_sqm,
        sales: year.sales,
      })),
    },
  ].filter((table) => table.rows.length);

  return (
    <div
      className={['flex flex-col gap-6', className].filter(Boolean).join(' ')}
      data-testid="place-figures"
    >
      <div className="grid grid-cols-1 gap-x-4 border-t border-foreground sm:grid-cols-2 lg:grid-cols-3">
        {figures.median_price_per_sqm != null ? (
          <div className="flex flex-col gap-0.5 border-b border-border py-3 pr-2">
            <span className="text-annot leading-4 text-muted-foreground">{t('medianPerSqm')}</span>
            <span className="font-mono text-h3 font-semibold leading-6 text-foreground">
              {formatPrice(figures.median_price_per_sqm, currency, locale)}/m²
            </span>
            {figures.first_quartile_price_per_sqm != null &&
            figures.third_quartile_price_per_sqm != null ? (
              <span className="font-mono text-annot leading-4 text-muted-foreground">
                {formatPrice(figures.first_quartile_price_per_sqm, currency, locale)} –{' '}
                {formatPrice(figures.third_quartile_price_per_sqm, currency, locale)}/m²
              </span>
            ) : null}
          </div>
        ) : null}

        {facts.map((fact) => (
          <div key={fact.label} className="flex flex-col gap-0.5 border-b border-border py-3 pr-2">
            <span className="text-annot leading-4 text-muted-foreground">{fact.label}</span>
            <span className="text-app leading-6 text-foreground">{fact.value}</span>
          </div>
        ))}
      </div>

      <ValuationNotes notes={figures.notes} />

      {tables.length ? (
        <div className="grid grid-cols-1 items-start gap-x-10 gap-y-6 lg:grid-cols-2">
          {tables.map(({ title, first, rows }) => (
            <table key={title} className="w-full border-collapse text-left">
              <caption className="pb-2 text-left text-app font-semibold text-foreground">
                {title}
              </caption>
              <thead className="border-y border-t-foreground border-b-border text-annot text-muted-foreground">
                <tr>
                  <th scope="col" className="py-2 pr-3 font-normal">
                    {first}
                  </th>
                  <th scope="col" className="py-2 pr-3 text-right font-normal">
                    {t('medianPerSqm')}
                  </th>
                  <th scope="col" className="py-2 text-right font-normal">
                    {t('salesColumn')}
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.key} className="border-b border-border">
                    <th scope="row" className="py-2.5 pr-3 text-app font-normal text-foreground">
                      {row.href ? (
                        <Link
                          href={row.href}
                          className="font-medium underline-offset-4 hover:underline"
                        >
                          {row.name}
                        </Link>
                      ) : (
                        row.name
                      )}
                    </th>
                    <td className="py-2.5 pr-3 text-right font-mono text-app font-semibold whitespace-nowrap text-foreground">
                      {formatPrice(Math.round(row.median), currency, locale)}
                    </td>
                    <td className="py-2.5 text-right font-mono text-annot text-muted-foreground">
                      {number.format(row.sales)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ))}
        </div>
      ) : null}

      {figures.comparables.length ? (
        <section className="flex flex-col gap-2">
          <h2 className="text-app font-semibold text-foreground">{t('sales')}</h2>
          <ul className="border-t border-foreground">
            {figures.comparables.map((comparable, index) => (
              <li
                key={`${comparable.deed_reference ?? 'sale'}-${index}`}
                className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-border py-2.5"
              >
                <span className="text-app leading-5 text-foreground">
                  {writtenAddress(comparable.address)}
                </span>
                <span className="font-mono text-annot leading-5 text-muted-foreground">
                  {comparable.area_sqm.toFixed(1)} m² ·{' '}
                  {formatPrice(comparable.price, currency, locale)} (
                  {formatPrice(comparable.price_per_sqm, currency, locale)}/m²) ·{' '}
                  {comparable.transaction_date}
                  {comparable.deed_reference ? ` · ${comparable.deed_reference}` : ''}
                </span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
