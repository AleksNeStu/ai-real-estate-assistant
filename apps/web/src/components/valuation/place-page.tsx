import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound, permanentRedirect } from 'next/navigation';
import { getTranslations } from 'next-intl/server';

import { ExtensionSlot } from '@/components/extension-slot';
import { AddressForm } from '@/components/landing/address-form';
import { PlaceFiguresView } from '@/components/valuation/place-figures';
import { PlaceLinks } from '@/components/valuation/place-links';
import { Breadcrumbs } from '@/components/ui/breadcrumbs';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import type { PlaceFigures, PlaceSummary } from '@/lib/api/places';
import { fetchServerPlaceCatalogue, fetchServerPlaceFigures } from '@/lib/api/server';
import { formatPrice, resolveLocale } from '@/lib/format';
import { SITE_NAME } from '@/lib/distribution';
import { OG_IMAGE } from '@/lib/metadata';
import { placeAlternates } from '@/lib/place-pages';
import { absoluteUrl } from '@/lib/site';
import { buildPlaceStructuredData, inlineJsonLd, type Crumb } from '@/lib/structured-data';
import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';
import { atTheHead, districtName, placeName } from './place-name';

type Say = Awaited<ReturnType<typeof getTranslations<'pages.place'>>>;

/** Below half a percent two medians are the same one. */
const NO_CHANGE = 0.005;

/** How many places of the same voivodeship a page links to. */
const NEARBY = 12;

/** Valuation / city / district: the path of a place page. */
export async function placeCrumbs(locale: string, figures: PlaceFigures): Promise<Crumb[]> {
  const t = await getTranslations({ locale, namespace: 'pages.valuation' });
  const tPlace = await getTranslations({ locale, namespace: 'pages.place' });
  const root = absoluteUrl(`/${locale}/valuation`);
  const crumbs = [
    { name: t('crumb'), url: root },
    {
      name: atTheHead(placeName(tPlace, locale, { ...figures, district: '' })),
      url: `${root}/${figures.slug}`,
    },
  ];
  if (figures.district) {
    crumbs.push({
      name: districtName(figures.district, locale),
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
export function placeAnswer(t: Say, figures: PlaceFigures, locale: string): string {
  const day = (value: string | null) =>
    value
      ? new Date(value).toLocaleDateString(resolveLocale(locale), {
          dateStyle: 'long',
          timeZone: 'UTC',
        })
      : '';
  const evidence = {
    count: figures.sample_size,
    start: day(figures.period_start),
    end: day(figures.period_end),
  };
  const { median_price_per_sqm: median } = figures;
  const { first_quartile_price_per_sqm: low, third_quartile_price_per_sqm: high } = figures;
  if (median === null || low === null || high === null) return t('basis', evidence);
  const money = (value: number) => formatPrice(Math.round(value), figures.currency, locale);
  return t('answer', { ...evidence, median: money(median), low: money(low), high: money(high) });
}

/** How the median of the last twelve months differs from the twelve before, or nothing. */
function placeChange(t: Say, figures: PlaceFigures, locale: string): string | null {
  const [now, before] = figures.by_year;
  if (!now || !before) return null;
  const change = now.median_price_per_sqm / before.median_price_per_sqm - 1;
  const same = Math.abs(change) < NO_CHANGE;
  const money = (value: number) => formatPrice(Math.round(value), figures.currency, locale);
  return t(same ? 'change.none' : change > 0 ? 'change.up' : 'change.down', {
    now: money(now.median_price_per_sqm),
    before: money(before.median_price_per_sqm),
    percent: new Intl.NumberFormat(resolveLocale(locale), {
      style: 'percent',
      maximumFractionDigits: 1,
    }).format(Math.abs(change)),
  });
}

/** The one address of a place page, whatever spelling led to it. */
const pathOf = ({ slug, district_slug }: PlaceFigures): string =>
  `/valuation/${[slug, district_slug].filter(Boolean).join('/')}`;

/**
 * The title, the description and the canonical of a place page.
 *
 * A district is not for a search engine. The register names streets and no districts, so its
 * figures are those of a few streets, and somebody who asks what the district costs would
 * take them for the whole of it. The page itself names the streets.
 */
export async function placeMetadata(
  locale: string,
  place: string,
  district?: string
): Promise<Metadata> {
  const figures = await fetchServerPlaceFigures(place, district);
  const path = figures
    ? pathOf(figures)
    : `/valuation/${[place, district].filter(Boolean).join('/')}`;
  const url = absoluteUrl(`/${locale}${path}`);
  const alternates = placeAlternates(locale, path);
  const t = await getTranslations({ locale, namespace: 'pages.place' });

  if (!figures) {
    // The register holds too little for this place: there is no page to index.
    return { title: t('page.notFoundTitle'), robots: { index: false, follow: true }, alternates };
  }

  const title = t('page.title', { place: atTheHead(placeName(t, locale, figures)) });
  const description = placeAnswer(t, figures, locale);
  return {
    title,
    description,
    alternates,
    ...(figures.district ? { robots: { index: false, follow: true } } : {}),
    openGraph: {
      title,
      description,
      url,
      siteName: SITE_NAME,
      type: 'website',
      images: [OG_IMAGE],
    },
    twitter: { card: 'summary_large_image', title, description, images: [OG_IMAGE.url] },
  };
}

/** The route of a place: read once, written as a page and as structured data. */
export async function PlaceRoute({
  locale,
  place,
  district,
}: {
  locale: string;
  place: string;
  district?: string;
}) {
  const figures = await fetchServerPlaceFigures(place, district);
  if (!figures) notFound();
  if (figures.slug !== place) permanentRedirect(`/${locale}${pathOf(figures)}`);

  const catalogue = await fetchServerPlaceCatalogue();
  const t = await getTranslations({ locale, namespace: 'pages.place' });
  const crumbs = await placeCrumbs(locale, figures);
  const structured = buildPlaceStructuredData(figures, {
    url: crumbs[crumbs.length - 1].url,
    locale,
    name: placeName(t, locale, figures),
    title: t('page.title', { place: atTheHead(placeName(t, locale, figures)) }),
    basis: placeAnswer(t, figures, locale),
    crumbs,
  });

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: inlineJsonLd(structured) }}
      />
      <PlacePage
        locale={locale}
        figures={figures}
        crumbs={crumbs}
        places={catalogue?.places ?? []}
      />
    </>
  );
}

/**
 * A place, as the register holds it.
 *
 * The page says what a square metre costs in a city, a district or a county, how many
 * registered sales that is measured on, the period those sales cover, and the sales
 * themselves. Nothing else: a place that carries more than the register can say is a page
 * with a claim on it.
 */
export default async function PlacePage({
  locale,
  figures,
  crumbs,
  places,
}: {
  locale: string;
  figures: PlaceFigures;
  crumbs: Crumb[];
  places: PlaceSummary[];
}) {
  const t = await getTranslations({ locale, namespace: 'pages.place' });
  const tNav = await getTranslations({ locale, namespace: 'nav' });
  const number = new Intl.NumberFormat(resolveLocale(locale));
  const percent = new Intl.NumberFormat(resolveLocale(locale), {
    style: 'percent',
    maximumFractionDigits: 1,
  });
  const { accuracy, county, streets } = figures;
  const change = placeChange(t, figures, locale);
  const href = (slug: string) => `/${locale}/valuation/${slug}`;
  const link = 'text-app font-medium text-foreground hover:underline';

  // The counties are in the directory, and a town names its own.
  const nearby = places
    .filter(
      ({ kind, region, slug }) =>
        kind === 'city' && region === figures.region && slug !== figures.slug
    )
    .slice(0, NEARBY);

  return (
    <div className={cn(pageShellClass('page', true), 'gap-6')}>
      <Breadcrumbs crumbs={crumbs} label={tNav('breadcrumb')} />
      <PageHeader
        title={t('heading', { place: atTheHead(placeName(t, locale, figures)) })}
        description={placeAnswer(t, figures, locale)}
        actions={<MonoAnnotation>{t('registerSource')}</MonoAnnotation>}
      />

      {figures.district && streets?.length ? (
        <p
          className="m-0 max-w-measure text-app leading-5 text-muted-foreground"
          data-testid="place-streets"
        >
          {t('streets', { streets: streets.join(', ') })}
        </p>
      ) : null}

      {change ? (
        <section className="flex max-w-measure flex-col gap-1.5" data-testid="place-change">
          <h2 className="m-0 text-app font-semibold">{t('question')}</h2>
          <p className="m-0 text-app leading-5 text-muted-foreground">{change}</p>
        </section>
      ) : null}

      <PlaceFiguresView figures={figures} locale={locale} />

      <ExtensionSlot name="place" place={figures} locale={locale} />

      {accuracy ? (
        <section className="flex max-w-measure flex-col gap-1.5" data-testid="place-accuracy">
          <h2 className="m-0 text-app font-semibold">{t('accuracyTitle')}</h2>
          <p className="m-0 text-app leading-5 text-muted-foreground">
            {t('accuracy', {
              tested: number.format(accuracy.tested),
              answered: percent.format(accuracy.answered),
              error: percent.format(accuracy.median_error),
            })}
          </p>
          <Link href={`/${locale}/metrics#accuracy`} className={link}>
            {t('accuracyLink')}
          </Link>
        </section>
      ) : null}

      <section className="flex flex-col gap-3">
        <h2 className="m-0 text-app font-semibold">{t('flatTitle')}</h2>
        <AddressForm
          locale={locale}
          slot="place_page"
          typed={figures.kind === 'city' ? { city: figures.place } : {}}
        />
      </section>

      {figures.districts.length ? (
        <nav className="flex flex-col gap-2" aria-label={t('districts')}>
          <h2 className="m-0 text-app font-semibold">{t('districts')}</h2>
          <PlaceLinks
            links={figures.districts.map((district) => ({
              name: districtName(district.name, locale),
              href: href(`${figures.slug}/${district.slug}`),
            }))}
          />
        </nav>
      ) : null}

      {nearby.length ? (
        <nav className="flex flex-col gap-2" aria-label={t('nearby', { region: figures.region })}>
          <h2 className="m-0 text-app font-semibold">{t('nearby', { region: figures.region })}</h2>
          <PlaceLinks links={nearby.map(({ name, slug }) => ({ name, href: href(slug) }))} />
        </nav>
      ) : null}

      <div className="flex flex-wrap gap-x-6 gap-y-1">
        {figures.district ? (
          <Link href={href(figures.slug)} className={link}>
            {t('wholeCity', { place: figures.place })}
          </Link>
        ) : null}
        {county ? (
          <Link href={href(county.slug)} className={link}>
            {t('wholeCounty', { place: t('county', { name: county.name }) })}
          </Link>
        ) : null}
        <Link href={`/${locale}/valuation`} className={link}>
          {t('backToForm')}
        </Link>
      </div>
    </div>
  );
}
