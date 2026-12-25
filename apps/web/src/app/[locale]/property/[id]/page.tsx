import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { getTranslations } from 'next-intl/server';

import { fetchServerRelated, readServerProperty } from '@/lib/api/server';
import { SITE_NAME } from '@/lib/distribution';
import { languageAlternates } from '@/lib/metadata';
import { buildPropertyStructuredData, type Crumb, inlineJsonLd } from '@/lib/structured-data';
import { absoluteUrl } from '@/lib/site';

import PropertyView from './property-view';

interface PropertyPageProps {
  params: Promise<{ locale: string; id: string }>;
}

/**
 * The page of one listing.
 *
 * WHY THE PAGE IS A SERVER COMPONENT
 *
 * The listing page was a client component: it fetched the listing after the
 * page had loaded. A crawler that does not run the JavaScript - and every
 * answer engine that quotes a page - received an empty shell with the site's
 * own title and no idea what the page was about. The page also had no
 * canonical, no structured data and no entry in the sitemap, so the one page
 * of the site that a buyer actually searches for ("two-room apartment in
 * Kraków, Old Town") was the one page a search engine could not read.
 *
 * The listing is now read on the server and handed to the client view, which
 * keeps everything the reader sees - the heart, the mortgage estimate, the
 * comparables - exactly as it was. What is new is that the page now arrives
 * with its content, its title and its structured data.
 */

/**
 * The title and the description of one listing.
 *
 * They are built from the listing itself - its name, its city, its price,
 * its rooms - because that is what a searcher types. The catalogue's titles
 * are sentences ("two-room apartment in Old Town"), which read as a title
 * and as a query at the same time.
 */
function describe(property: {
  title?: string;
  city: string;
  property_type?: string;
  district?: string;
  rooms?: number;
  area_sqm?: number;
  price?: number;
  currency?: string;
  description?: string;
}): { title: string; description: string } {
  const name = property.title || `${property.property_type ?? 'property'} in ${property.city}`;
  const where = [property.district, property.city].filter(Boolean).join(', ');
  const facts = [
    property.rooms ? `${property.rooms} room${property.rooms === 1 ? '' : 's'}` : null,
    property.area_sqm ? `${property.area_sqm} m²` : null,
    property.price
      ? `${property.price.toLocaleString('en-US')} ${property.currency ?? 'PLN'}`
      : null,
  ].filter(Boolean);

  const title = `${name} — ${where}`;
  const description =
    property.description?.trim() ||
    `${name} in ${where}${facts.length ? `. ${facts.join(', ')}` : ''}. Search, compare and analyse listings with PropVector AI.`;

  return { title, description: description.slice(0, 300) };
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string; id: string }>;
}): Promise<Metadata> {
  const { locale, id } = await params;
  const result = await readServerProperty(id);
  const property = result.status === 'found' ? result.property : null;
  const url = absoluteUrl(`/${locale}/property/${id}`);

  if (!property) {
    // A listing that is not there is not a page anybody should index. One the
    // catalogue could not be asked about keeps its place in the index.
    const missing = result.status === 'missing';
    return {
      title: missing ? 'Property not found' : 'Property',
      ...(missing ? { robots: { index: false, follow: true } } : {}),
      alternates: { canonical: url, languages: languageAlternates(`/property/${id}`) },
    };
  }

  const { title, description } = describe(property);

  return {
    title,
    description,
    alternates: {
      canonical: url,
      // The same listing, in every language the site carries.
      languages: languageAlternates(`/property/${id}`),
    },
    openGraph: {
      title,
      description,
      url,
      siteName: SITE_NAME,
      type: 'website',
      images: property.images?.[0] ? [{ url: property.images[0] }] : undefined,
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
    },
  };
}

export default async function PropertyPage({ params }: PropertyPageProps) {
  const { locale, id } = await params;

  const [result, related] = await Promise.all([
    readServerProperty(id),
    fetchServerRelated(id, 3),
  ]);
  // A listing the catalogue does not hold is a 404, with that status. A
  // catalogue that cannot be reached is not: the view asks again.
  if (result.status === 'missing') notFound();
  const property = result.status === 'found' ? result.property : null;

  const url = absoluteUrl(`/${locale}/property/${id}`);
  const t = await getTranslations({ locale, namespace: 'nav' });
  const crumbs: Crumb[] = property
    ? [
        { name: t('search'), url: absoluteUrl(`/${locale}/search`) },
        {
          name: property.city,
          url: absoluteUrl(`/${locale}/search?q=${encodeURIComponent(property.city)}`),
        },
        { name: property.title || id, url },
      ]
    : [];

  return (
    <>
      {property ? (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: inlineJsonLd(
              buildPropertyStructuredData(property, { url, locale, crumbs }),
            ),
          }}
        />
      ) : null}
      <PropertyView
        propertyId={id}
        initialProperty={property}
        initialRelated={related}
        crumbs={crumbs}
      />
    </>
  );
}
