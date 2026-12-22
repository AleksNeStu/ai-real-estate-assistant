import Link from 'next/link';
import { getTranslations } from 'next-intl/server';

import { PlaceFiguresView } from '@/components/valuation/place-figures';
import { Breadcrumbs } from '@/components/ui/breadcrumbs';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import type { PlaceFigures } from '@/lib/api/places';
import { formatPrice } from '@/lib/format';
import { absoluteUrl } from '@/lib/site';
import type { Crumb } from '@/lib/structured-data';
import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';

/**
 * A place, as the register holds it.
 *
 * The page says four things about a city or a district: what a square metre
 * costs there, how many registered sales that is measured on, the period
 * those sales cover, and the sales themselves. Nothing else - a place that
 * carries more than the register can say is a page with a claim on it.
 *
 * The figures are read by the route, which has to read them anyway to decide
 * whether the page exists at all and to write the structured data onto it.
 * Passing them in keeps the page a rendering of one read.
 */
export interface PlacePageProps {
  locale: string;
  figures: PlaceFigures;
  crumbs: Crumb[];
}

/** Valuation / city / district: the path of a place page. */
export async function placeCrumbs(locale: string, figures: PlaceFigures): Promise<Crumb[]> {
  const t = await getTranslations({ locale, namespace: 'pages.valuation' });
  const root = absoluteUrl(`/${locale}/valuation`);
  const crumbs = [
    { name: t('crumb'), url: root },
    { name: figures.place, url: `${root}/${figures.slug}` },
  ];
  if (figures.district) {
    crumbs.push({
      name: figures.district,
      url: `${root}/${figures.slug}/${figures.district_slug}`,
    });
  }
  return crumbs;
}

/**
 * The answer in one sentence: the price, the range, the sales, the period.
 *
 * It is the sentence a reader quotes and an answer engine lifts, so it says
 * all four things or falls back to the evidence alone when there is no median.
 */
export function placeAnswer(
  t: Awaited<ReturnType<typeof getTranslations<'pages.place'>>>,
  figures: PlaceFigures,
  locale: string
): string {
  const evidence = {
    count: figures.sample_size,
    start: figures.period_start ?? '',
    end: figures.period_end ?? '',
  };
  const { median_price_per_sqm: median } = figures;
  const { first_quartile_price_per_sqm: low, third_quartile_price_per_sqm: high } = figures;
  if (median === null || low === null || high === null) return t('basis', evidence);
  const money = (value: number) => formatPrice(Math.round(value), figures.currency, locale);
  return t('answer', { ...evidence, median: money(median), low: money(low), high: money(high) });
}

export default async function PlacePage({ locale, figures, crumbs }: PlacePageProps) {
  const t = await getTranslations({ locale, namespace: 'pages.place' });

  const place = figures.district
    ? `${figures.district}, ${figures.place}`
    : figures.place;

  return (
    <div className={cn(pageShellClass('page', true), 'gap-6')}>
      <Breadcrumbs crumbs={crumbs} label={(await getTranslations({ locale, namespace: 'nav' }))('breadcrumb')} />
      <PageHeader
        title={t('heading', { place })}
        description={placeAnswer(t, figures, locale)}
        actions={<MonoAnnotation>{t('registerSource')}</MonoAnnotation>}
      />

      <PlaceFiguresView figures={figures} locale={locale} />

      <div className="flex flex-wrap gap-x-6 gap-y-1">
        {figures.district ? (
          <Link
            href={`/${locale}/valuation/${figures.slug}`}
            className="text-app font-medium text-foreground hover:underline"
          >
            {t('wholeCity', { place: figures.place })}
          </Link>
        ) : null}
        <Link
          href={`/${locale}/valuation`}
          className="text-app font-medium text-foreground hover:underline"
        >
          {t('backToForm')}
        </Link>
      </div>
    </div>
  );
}
