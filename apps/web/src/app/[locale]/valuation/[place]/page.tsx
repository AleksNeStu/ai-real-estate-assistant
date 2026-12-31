import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { getTranslations } from 'next-intl/server';

import { placeMetadata, PlaceRoute } from '@/components/valuation/place-page';
import { AddressForm } from '@/components/landing/address-form';
import { RegisterValuation } from '@/components/valuation/register-valuation';
import { ValuationShare } from '@/components/valuation/valuation-share';
import { Breadcrumbs } from '@/components/ui/breadcrumbs';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import { fetchServerValuation } from '@/lib/api/server';
import { SITE_NAME } from '@/lib/distribution';
import { languageAlternates, OG_IMAGE } from '@/lib/metadata';
import { metrics } from '@/lib/metrics';
import { absoluteUrl } from '@/lib/site';
import { buildValuationStructuredData, inlineJsonLd } from '@/lib/structured-data';
import type { ValuationResponse } from '@/lib/api/tools';
import { decodeValuationSlug, spelledAddress, type ValuationSubject } from '@/lib/valuation-slug';
import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';

interface ValuationRouteProps {
  params: Promise<{ locale: string; place: string }>;
}

/**
 * Two kinds of page, one path.
 *
 * `/valuation/{slug}` is the answer about one address - the slug carries the
 * city, the street, the area and the rooms. `/valuation/{city}` is the
 * figures of a whole city, and `/valuation/{city}/{district}` the figures of
 * one district of it.
 *
 * The address slug is the one with a separator in it; a city slug is a single
 * word. So the route reads the segment and hands it to the page it names.
 *
 * WHY THE ANSWER IS READ ON THE SERVER
 *
 * The interactive valuation page answers in the browser: the reader types an
 * address, the register answers, and the answer is gone with the tab. It
 * cannot be shared, it cannot be indexed, and it carries no structured data.
 *
 * This page is the answer with a URL. The address is in the link, so the
 * page is reached by the same address every time - and because the page is
 * read on the server, a crawler that does not run the JavaScript receives
 * the estimate, the sales it rests on, the period they cover and the
 * structured data, not an empty shell.
 */
const isAddressSlug = (place: string): boolean => place.includes('~');

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string; place: string }>;
}): Promise<Metadata> {
  const { locale, place } = await params;
  return isAddressSlug(place) ? addressMetadata(locale, place) : placeMetadata(locale, place);
}

async function addressMetadata(locale: string, slug: string): Promise<Metadata> {
  const subject = decodeValuationSlug(slug);
  const url = absoluteUrl(`/${locale}/valuation/${slug}`);
  const t = await getTranslations({ locale, namespace: 'pages.valuation' });

  if (!subject) {
    // A link that names no place is not a page anybody should index.
    return {
      title: t('page.notFoundTitle'),
      robots: { index: false, follow: true },
      alternates: { canonical: url, languages: languageAlternates(`/valuation/${slug}`) },
    };
  }

  const { valuation } = await readValuation(subject);
  const address = addressOf(subject, valuation);

  if (!valuation || typeof valuation.estimated_value !== 'number') {
    // Too few registered sales to price the place: the page carries the sales
    // but no number, and a page without an answer has nothing to index.
    return {
      title: t('page.title', { address }),
      description: t('page.noAnswerBody'),
      robots: { index: false, follow: true },
      alternates: { canonical: url, languages: languageAlternates(`/valuation/${slug}`) },
    };
  }

  const title = t('page.title', { address });
  const description = t('page.description', {
    count: valuation.sample_size ?? 0,
    start: valuation.period_start ?? '',
    end: valuation.period_end ?? '',
  });

  return {
    title,
    description,
    alternates: {
      canonical: url,
      // The same answer, in every language the site carries.
      languages: languageAlternates(`/valuation/${slug}`),
    },
    openGraph: {
      title,
      description,
      url,
      siteName: SITE_NAME,
      type: 'website',
      // A page-level social block REPLACES the one the layout declares, so it
      // has to carry the image too - otherwise a link preview of this page has
      // no picture.
      images: [OG_IMAGE],
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
      images: [OG_IMAGE.url],
    },
  };
}

/** A register that cannot be read is said so on the page: it is not a place with too few sales. */
async function readValuation(subject: ValuationSubject) {
  try {
    return { valuation: await fetchServerValuation(subject), failed: false };
  } catch (error) {
    console.error('The valuation of an address page failed:', error);
    return { valuation: null, failed: true };
  }
}

/** The address the way the register writes it, or the way the answer does. */
function addressOf(subject: ValuationSubject, valuation: ValuationResponse | null): string {
  const named = valuation?.comparison_area ? [{ address: valuation.comparison_area }] : [];
  return spelledAddress(subject, [...(valuation?.comparables ?? []), ...named]);
}

/**
 * Where the sales are from.
 *
 * Too few sales on the street, and the answer rests on the whole town while it
 * still repeats the street it was asked about. The sales say which it was.
 */
function comparedArea(subject: ValuationSubject, valuation: ValuationResponse): string | null {
  const asked = [subject.street, subject.city].filter(Boolean).join(', ');
  const area = valuation.comparison_area;
  if (area !== asked) {
    // The register's own capitals and the link's lower-case town are spelled like the sales under them.
    if (!area) return null;
    const parts = area.split(', ');
    const town = parts.pop() as string;
    return addressOf({ city: town, street: parts.join(', ') || null }, valuation);
  }
  const address = addressOf(subject, valuation);
  const street = address.split(', ')[0].toLowerCase();
  const onStreet = valuation.comparables.some((sale) =>
    sale.address.toLowerCase().startsWith(street)
  );
  return onStreet ? address : addressOf({ city: subject.city }, valuation);
}

export default async function ValuationRoute({ params }: ValuationRouteProps) {
  const { locale, place } = await params;

  if (!isAddressSlug(place)) {
    return <PlaceRoute locale={locale} place={place} />;
  }

  const subject = decodeValuationSlug(place);
  if (!subject) notFound();

  const t = await getTranslations({ locale, namespace: 'pages.valuation' });
  const { valuation, failed } = await readValuation(subject);
  const url = absoluteUrl(`/${locale}/valuation/${place}`);
  const address = addressOf(subject, valuation);

  // A crawler reads the address as it is written, too.
  const city = addressOf({ city: subject.city }, valuation);
  const spelled = {
    ...subject,
    city,
    street: subject.street ? address.slice(0, -`, ${city}`.length) : null,
  };

  const basis =
    valuation && valuation.sample_size != null
      ? t('page.basis', {
          count: valuation.sample_size,
          start: valuation.period_start ?? '',
          end: valuation.period_end ?? '',
        })
      : undefined;

  const crumbs = [
    { name: t('crumb'), url: absoluteUrl(`/${locale}/valuation`) },
    { name: address, url },
  ];
  const tNav = await getTranslations({ locale, namespace: 'nav' });

  return (
    <div className={cn(pageShellClass('page', true), 'gap-6')}>
      <Breadcrumbs crumbs={crumbs} label={tNav('breadcrumb')} />
      {valuation ? (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: inlineJsonLd(
              buildValuationStructuredData(valuation, spelled, { url, locale, basis, crumbs })
            ),
          }}
        />
      ) : null}

      <PageHeader
        title={t('page.heading', { address })}
        description={
          basis ??
          t(failed ? 'page.failedBody' : valuation ? 'page.noAnswerBody' : 'page.unknownBody')
        }
        actions={<MonoAnnotation>{t('registerSource')}</MonoAnnotation>}
      />

      {valuation ? (
        <>
          <RegisterValuation
            result={{ ...valuation, comparison_area: comparedArea(subject, valuation) }}
          />
          <ValuationShare url={url} />
          <Link
            href={`/${locale}/valuation`}
            className="text-app font-medium text-foreground hover:underline"
          >
            {t('page.backToForm')}
          </Link>
        </>
      ) : (
        <>
          {failed ? null : (
            <p className="m-0 max-w-measure text-app leading-5 text-muted-foreground">
              {t('page.unknownHint', {
                silent: metrics.accuracy.counties_without_town,
                counties: metrics.accuracy.register_counties,
              })}
            </p>
          )}
          <AddressForm
            locale={locale}
            slot="valuation_again"
            typed={{
              city,
              street: spelled.street ?? undefined,
              area: subject.area_sqm ? String(subject.area_sqm) : undefined,
            }}
          />
        </>
      )}
    </div>
  );
}
