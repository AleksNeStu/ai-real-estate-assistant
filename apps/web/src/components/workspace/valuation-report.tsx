'use client';

import { useLocale, useTranslations } from 'next-intl';

import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { SectionHeader } from '@/components/ui/page-header';
import { dayInWords } from '@/lib/day';
import { formatPrice, resolveLocale } from '@/lib/format';
import type { Deed, ValuationFigures } from '@/lib/types';

/**
 * A valuation and everything it stands on.
 *
 * The agent and the reader of the link see the same: the number, how it was computed,
 * how far such numbers are from real prices, every deed, and every deed that was left
 * out with the reason.
 */
export function ValuationReport({
  figures,
  act,
}: {
  figures: ValuationFigures;
  /** What the agent can do with a deed. The reader of a link can do nothing. */
  act?: (deed: Deed) => React.ReactNode;
}) {
  const t = useTranslations('valuationReport');
  const locale = useLocale();
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 2 });
  const percent = new Intl.NumberFormat(resolveLocale(locale), {
    style: 'percent',
    maximumFractionDigits: 1,
  });
  const money = (value: number) => formatPrice(value, 'PLN', locale);
  const { estimate, low, high, accuracy } = figures;
  const used = figures.deeds.filter((deed) => deed.used);
  const leftOut = figures.deeds.filter((deed) => deed.left_out);
  const spare = figures.deeds.filter((deed) => !deed.used && !deed.left_out);

  return (
    <div className="flex flex-col gap-10">
      {estimate && low && high ? (
        <div className="flex flex-wrap items-end gap-x-10 gap-y-4 border-y border-foreground py-5">
          <Figure name={t('estimate')} testId="estimate" loud>
            {money(estimate)}
          </Figure>
          <Figure name={t('range')}>{`${money(low)} – ${money(high)}`}</Figure>
          <Figure name={t('perSqm')}>{money(figures.price_per_sqm ?? 0)}</Figure>
        </div>
      ) : (
        <div className="flex flex-col gap-1 border-y border-foreground py-5" role="status">
          <span className="text-h3 font-semibold text-foreground">{t('tooFew')}</span>
          <p className="m-0 max-w-prose text-app text-foreground">
            {t('tooFewText', { count: figures.used_count, enough: figures.enough })}
          </p>
        </div>
      )}

      {estimate ? (
        <section className="flex flex-col gap-3" aria-label={t('how')}>
          <SectionHeader title={t('how')} />
          <p className="m-0 max-w-prose text-app text-foreground">
            {t('howText', { count: figures.used_count, area: number.format(figures.area_sqm) })}{' '}
            {t(`markets.${figures.market}`)}
          </p>
          {figures.located ? null : (
            <p className="m-0 max-w-prose text-app text-warning">{t('notLocated')}</p>
          )}
          {accuracy ? (
            <p className="m-0 max-w-prose text-app text-foreground" data-testid="accuracy">
              {t('accuracy', {
                tested: number.format(accuracy.tested),
                error: percent.format(accuracy.median_error),
                inside: Math.round(accuracy.in_range * 100),
              })}
            </p>
          ) : null}
        </section>
      ) : null}

      <Deeds title={t('deeds', { count: used.length })} deeds={used} act={act} testId="used-deed" />
      <Deeds title={t('leftOut')} deeds={leftOut} act={act} testId="left-out-deed" />
      {act && spare.length ? (
        <details>
          <summary className="w-fit cursor-pointer py-2.5 text-app font-medium text-foreground focus-visible:outline-2 focus-visible:outline-ring">
            {t('spare', { count: spare.length })}
          </summary>
          <Deeds deeds={spare} testId="spare-deed" />
        </details>
      ) : null}

      <div className="flex max-w-prose flex-col gap-1 text-label text-muted-foreground">
        <p className="m-0">{t('source')}</p>
        <p className="m-0">{t('notice')}</p>
      </div>
    </div>
  );
}

function Figure({
  name,
  loud = false,
  testId,
  children,
}: {
  name: string;
  loud?: boolean;
  testId?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-label text-muted-foreground">{name}</span>
      <span
        className={
          loud
            ? 'font-mono text-title font-semibold text-foreground'
            : 'font-mono text-body font-semibold text-foreground'
        }
        data-testid={testId}
      >
        {children}
      </span>
    </div>
  );
}

/** The deeds as lines and not as a table: seven columns do not fit a phone. */
function Deeds({
  title,
  deeds,
  act,
  testId,
}: {
  title?: string;
  deeds: Deed[];
  act?: (deed: Deed) => React.ReactNode;
  testId: string;
}) {
  const t = useTranslations('valuationReport');
  const locale = useLocale();
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 1 });
  const money = (value: number) => formatPrice(value, 'PLN', locale);
  if (!deeds.length) return null;

  const list = (
    <ul className="m-0 list-none border-t border-foreground p-0">
      {deeds.map((deed) => (
        <li
          key={deed.id}
          className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 border-b border-border py-3"
          data-testid={testId}
        >
          <div className="flex min-w-0 flex-1 basis-64 flex-col gap-0.5">
            <span className="break-words text-app font-medium text-foreground">{deed.address}</span>
            <span className="text-label text-muted-foreground">
              {[
                dayInWords(deed.sold_on, locale, 'long'),
                `${number.format(deed.area_sqm)} m²`,
                deed.rooms ? t('rooms', { count: deed.rooms }) : null,
                typeof deed.distance === 'number'
                  ? t('distance', { metres: number.format(deed.distance) })
                  : null,
              ]
                .filter(Boolean)
                .join(' · ')}
            </span>
            {deed.reference ? (
              <MonoAnnotation className="break-words">{deed.reference}</MonoAnnotation>
            ) : null}
            {deed.left_out ? (
              <span className="break-words text-label text-warning">
                {t('because', { reason: deed.left_out })}
              </span>
            ) : null}
          </div>
          <div className="flex flex-col gap-0.5 sm:items-end">
            <span className="font-mono text-app text-foreground">{money(deed.price)}</span>
            <span className="font-mono text-label text-muted-foreground">
              {t('each', { price: money(deed.price_per_sqm) })}
            </span>
          </div>
          {act?.(deed)}
        </li>
      ))}
    </ul>
  );
  if (!title) return list;
  return (
    <section className="flex flex-col gap-3" aria-label={title}>
      <SectionHeader title={title} />
      {list}
    </section>
  );
}
