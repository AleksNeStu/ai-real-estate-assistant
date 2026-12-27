import { defaultLocale, type Locale } from '@/i18n/config';
import type { Property } from './types';
import { extensions } from '../extensions';
import { PLANS } from './plans';
import { absoluteUrl, SITE_URL } from './site';

/**
 * Localized strings of the JSON-LD document.
 *
 * The lib stays free of any i18n dependency: the caller reads the strings
 * from the message catalogue and hands them over as `copy`. Without a copy
 * the English defaults are used, which keeps the document valid in every
 * locale even if a translation is missing.
 */
export interface StructuredDataCopy {
  description: string;
  keywords: string;
  /** The supported languages, named in the reader's language. */
  languages: string[];
}

const DEFAULT_COPY: StructuredDataCopy = {
  description:
    'Open-source conversational AI platform for property search and market analytics. Built with FastAPI, Next.js, and ChromaDB.',
  keywords: 'real estate,property search,AI,chatbot,conversational AI',
  languages: [
    'English',
    'Polish',
    'Russian',
    'German',
    'French',
    'Spanish',
    'Italian',
    'Portuguese',
    'Turkish',
    'Ukrainian',
  ],
};

/**
 * Build a Schema.org @graph JSON-LD structure for the PropVector AI Demo.
 *
 * It is the graph of EVERY page, so it holds only what is true of every page:
 *   - Organization  — the project maintainer entity
 *   - WebSite       — the canonical deployed application
 *   - SoftwareApplication — the OSS product itself
 *
 * The FAQ is not here. A FAQPage says "these questions are on this page", and
 * they are on the landing page only: see `buildFaqStructuredData`.
 *
 * All @id anchors use the SITE_URL origin for stability.
 * Claims are limited to facts visible in the README and package metadata:
 *   MIT license (free / price "0"), GitHub source, 10 supported languages,
 *   and PropVector AI as a sameAs related link — NOT the canonical app URL.
 *
 * @param locale — the current locale (BCP-47 two-letter tag)
 * @param copy — localized description, keywords and language names
 */
export function buildStructuredData(
  locale: Locale,
  copy: Partial<StructuredDataCopy> = {}
): Record<string, unknown> {
  const c: StructuredDataCopy = { ...DEFAULT_COPY, ...copy };
  const origin = SITE_URL.origin;
  const githubUrl = 'https://github.com/AleksNeStu/ai-real-estate-assistant';
  const propVectorUrl = 'https://propvectorai.com';
  // The live demo IS the canonical origin — the app is served from the same
  // host the structured data describes, so this follows SITE_URL instead of
  // carrying a second hard-coded hostname that can drift from it.
  const liveDemoUrl = origin;

  // Stable @id anchors under the canonical origin
  const orgId = `${origin}/#organization`;
  const siteId = `${origin}/#website`;
  const appId = `${origin}/#softwareapplication`;

  const supportedLanguages = c.languages;

  // A distribution is another product: no source code, no licence and no price of this one.
  if (extensions.site) {
    const { name, publisher, description, keywords } = extensions.site;
    return {
      '@context': 'https://schema.org',
      '@graph': [
        {
          '@type': 'Organization',
          '@id': orgId,
          name: publisher.name,
          url: publisher.url,
          ...(publisher.logo ? { logo: absoluteUrl(publisher.logo) } : {}),
          ...(publisher.email ? { email: publisher.email } : {}),
          ...(publisher.address
            ? {
                address: {
                  '@type': 'PostalAddress',
                  streetAddress: publisher.address.street,
                  postalCode: publisher.address.postalCode,
                  addressLocality: publisher.address.city,
                  addressCountry: publisher.address.country,
                },
              }
            : {}),
        },
        {
          '@type': 'WebSite',
          '@id': siteId,
          name,
          description: description(locale),
          // The root only sends the reader on to a language.
          url: absoluteUrl(`/${defaultLocale}`),
          inLanguage: locale,
          keywords: keywords.join(','),
          publisher: { '@id': orgId },
        },
      ],
    };
  }

  return {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Organization',
        '@id': orgId,
        name: 'NestLab Tech',
        url: 'https://nestlab.tech',
        sameAs: [githubUrl, propVectorUrl],
      },
      {
        '@type': 'WebSite',
        '@id': siteId,
        name: 'PropVector AI Demo',
        url: liveDemoUrl,
        inLanguage: locale,
        isAccessibleForFree: true,
        keywords: c.keywords,
      },
      {
        '@type': 'SoftwareApplication',
        '@id': appId,
        name: 'PropVector AI Demo',
        description: c.description,
        applicationCategory: 'BusinessApplication',
        operatingSystem: 'Web',
        url: liveDemoUrl,
        codeRepository: githubUrl,
        isPartOf: {
          '@type': 'WebSite',
          '@id': `${propVectorUrl}/#website`,
          name: 'PropVector AI',
          url: propVectorUrl,
        },
        availableLanguage: supportedLanguages,
        offers: {
          '@type': 'Offer',
          price: String(PLANS.free.monthly),
          priceCurrency: PLANS.free.currency,
          availability: 'https://schema.org/OnlineOnly',
        },
        license: 'https://spdx.org/licenses/MIT',
      },
    ],
  };
}

/**
 * The questions of one page, as that page shows them.
 *
 * The caller passes the very strings it renders, so the graph cannot answer a
 * question the reader does not see.
 */
export function buildFaqStructuredData(
  items: { question: string; answer: string }[],
  { url, locale }: { url: string; locale: string }
): Record<string, unknown> {
  return {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    '@id': `${url}#faq`,
    inLanguage: locale,
    mainEntity: items.map(({ question, answer }) => ({
      '@type': 'Question',
      name: question,
      acceptedAnswer: { '@type': 'Answer', text: answer },
    })),
  };
}

/** One step of the path from the site to the page. */
export interface Crumb {
  name: string;
  /** The absolute address of the step. */
  url: string;
}

/** The path to a page, in the words the page's own breadcrumb shows. */
export function breadcrumbNode(url: string, crumbs: Crumb[]): Record<string, unknown> {
  return {
    '@type': 'BreadcrumbList',
    '@id': `${url}#breadcrumb`,
    itemListElement: crumbs.map((crumb, index) => ({
      '@type': 'ListItem',
      position: index + 1,
      name: crumb.name,
      item: crumb.url,
    })),
  };
}

/** Where the catalogue's registered sales come from: flats that were sold and are not for sale. */
const REGISTER_OF_SALES = 'rcn';

/** Which schema.org type a property type of the catalogue is. */
const ACCOMMODATION_TYPES: Record<string, string> = {
  apartment: 'Apartment',
  studio: 'Apartment',
  loft: 'Apartment',
  house: 'House',
  townhouse: 'House',
  villa: 'SingleFamilyResidence',
};

/**
 * The structured data of ONE listing.
 *
 * The site-level document (above) describes the product. A listing page
 * describes a flat: where it is, what it is, what it costs. An answer engine
 * asked "a two-room apartment in Kraków under 500k" can only quote a page
 * that says so in a form it can read - and a search engine can only rank a
 * page whose subject it can identify.
 *
 * The graph carries:
 *   - RealEstateListing — the page: an offer to sell or let a home
 *   - Apartment / House — the home, with its address, position and rooms.
 *                    (`Property` is schema.org's word for an attribute; a flat
 *                    marked up with it was read as nothing.)
 *   - Offer        — the price, the currency and what the price is (a rent
 *                    or a sale), which is the field a buyer filters on
 *   - BreadcrumbList — where the listing sits in the site
 *
 * Everything is taken from the listing the page already shows. Nothing is
 * invented: a listing without a price carries no offer, and a listing without
 * a position carries no geo. A flat from the register of sales was sold: it is
 * no listing and carries no offer, and the day it was read is not a day it was posted.
 */
export function buildPropertyStructuredData(
  property: Property,
  options: { url: string; locale: string; crumbs: Crumb[] }
): Record<string, unknown> {
  const { url, locale, crumbs } = options;
  const sold = property.source_platform === REGISTER_OF_SALES;
  const home = ACCOMMODATION_TYPES[(property.property_type ?? '').toLowerCase()] ?? 'Accommodation';

  const addressParts = [
    property.address,
    property.neighborhood,
    property.district,
    property.city,
    property.region,
    property.country,
  ].filter((part): part is string => Boolean(part));

  const propertyNode: Record<string, unknown> = {
    '@type': home,
    '@id': `${url}#home`,
    name: property.title || `${property.property_type} in ${property.city}`,
    description: property.description || undefined,
  };
  const listingNode: Record<string, unknown> = {
    '@type': sold ? 'WebPage' : 'RealEstateListing',
    '@id': `${url}#listing`,
    name: propertyNode.name,
    url,
    inLanguage: locale,
    mainEntity: { '@id': `${url}#home` },
    ...(property.images?.length ? { image: property.images.slice(0, 4) } : {}),
    ...(property.scraped_at && !sold ? { datePosted: property.scraped_at } : {}),
  };

  if (addressParts.length) {
    propertyNode.address = {
      '@type': 'PostalAddress',
      streetAddress: property.address,
      addressLocality: property.city,
      addressRegion: property.region,
      addressCountry: property.country,
    };
  }

  if (typeof property.latitude === 'number' && typeof property.longitude === 'number') {
    propertyNode.geo = {
      '@type': 'GeoCoordinates',
      latitude: property.latitude,
      longitude: property.longitude,
    };
  }

  if (typeof property.rooms === 'number') {
    propertyNode.numberOfRooms = property.rooms;
  }
  if (typeof property.bathrooms === 'number') {
    propertyNode.numberOfBathroomsTotal = property.bathrooms;
  }
  if (typeof property.area_sqm === 'number') {
    propertyNode.floorSize = {
      '@type': 'QuantitativeValue',
      value: property.area_sqm,
      unitCode: 'MTK',
    };
  }
  if (typeof property.year_built === 'number') {
    propertyNode.yearBuilt = property.year_built;
  }
  if (typeof property.floor === 'number') {
    propertyNode.floorLevel = property.floor;
  }
  if (property.property_type) {
    propertyNode.accommodationCategory = property.property_type;
  }

  if (typeof property.price === 'number' && !sold) {
    listingNode.offers = {
      '@type': 'Offer',
      price: property.price,
      priceCurrency: property.currency || 'PLN',
      availability: 'https://schema.org/InStock',
      itemOffered: { '@id': `${url}#home` },
      businessFunction:
        property.listing_type === 'sale'
          ? 'http://purl.org/goodrelations/v1#Sell'
          : 'http://purl.org/goodrelations/v1#LeaseOut',
      url,
    };
  }

  return {
    '@context': 'https://schema.org',
    '@graph': [listingNode, propertyNode, breadcrumbNode(url, crumbs)],
  };
}

/**
 * The structured data of ONE valuation.
 *
 * The listing page describes a flat that is for sale. A valuation page
 * describes a place and what the people who bought there paid for it - and
 * the graph says so in the form an answer engine can read:
 *
 *   - Residence — the place: its address, its size, its number of rooms
 *   - Offer     — the estimate: the price, the currency, and the place it
 *                 is an offer for
 *   - BreadcrumbList — where the answer sits in the site
 *
 * The price comes from the register, so it is the register's number and not
 * an asking price. When the register could not price the place there is no
 * offer node at all - a page that carries a price it does not have is worse
 * than a page that carries none.
 */
export function buildValuationStructuredData(
  valuation: {
    estimated_value?: number | null;
    currency?: string | null;
    comparison_area?: string | null;
    sample_size?: number | null;
    period_start?: string | null;
    period_end?: string | null;
  },
  subject: {
    city: string;
    street?: string | null;
    area_sqm?: number | null;
    rooms?: number | null;
  },
  options: { url: string; locale: string; basis?: string; crumbs: Crumb[] }
): Record<string, unknown> {
  const { url, locale } = options;
  const street = subject.street?.trim();

  const residenceNode: Record<string, unknown> = {
    '@type': 'Residence',
    '@id': `${url}#residence`,
    name: [street, subject.city].filter(Boolean).join(', '),
    url,
    inLanguage: locale,
  };

  residenceNode.address = {
    '@type': 'PostalAddress',
    streetAddress: street || undefined,
    addressLocality: subject.city,
  };

  if (typeof subject.area_sqm === 'number') {
    residenceNode.floorSize = {
      '@type': 'QuantitativeValue',
      value: subject.area_sqm,
      unitCode: 'MTK',
    };
  }

  if (typeof subject.rooms === 'number') {
    residenceNode.numberOfRooms = subject.rooms;
  }

  const graph: Record<string, unknown>[] = [residenceNode];

  if (typeof valuation.estimated_value === 'number') {
    graph.push({
      '@type': 'Offer',
      '@id': `${url}#offer`,
      price: valuation.estimated_value,
      priceCurrency: valuation.currency || 'PLN',
      url,
      itemOffered: { '@id': `${url}#residence` },
      // The evidence the estimate rests on travels with it: how many sales,
      // and over which period they were registered.
      ...(options.basis ? { description: options.basis } : {}),
    });
  }

  graph.push(breadcrumbNode(url, options.crumbs));

  return {
    '@context': 'https://schema.org',
    '@graph': graph,
  };
}

/**
 * The structured data of ONE place.
 *
 * The listing page describes a flat that is for sale. The valuation page
 * describes one address and what the people who bought there paid. A place
 * page describes a city, a district or a county and what a square metre costs
 * there - so the graph says so in the form an answer engine can read:
 *
 *   - Dataset - the figure, the sales it is measured on, their period, their source
 *   - Place - the place: its name and where it is
 *   - BreadcrumbList - where the page sits in the site
 *
 * The numbers travel together: how many registered sales the figure is
 * measured on and the period they cover. A price per square metre without
 * the sales under it is a claim, and the graph is where a claim is read.
 */
export function buildPlaceStructuredData(
  figures: {
    kind: 'city' | 'county';
    place: string;
    region: string;
    median_price_per_sqm?: number | null;
    sample_size?: number | null;
    period_start?: string | null;
    period_end?: string | null;
    currency?: string | null;
  },
  options: {
    url: string;
    locale: string;
    /** What the page calls the place, and its title. */
    name: string;
    title: string;
    /** The answer in one sentence. */
    basis: string;
    crumbs: Crumb[];
  }
): Record<string, unknown> {
  const { url, locale, name, title, basis } = options;
  const county = figures.kind === 'county';

  const placeNode: Record<string, unknown> = {
    '@type': county ? 'AdministrativeArea' : 'Place',
    '@id': `${url}#place`,
    name,
    url,
    address: {
      '@type': 'PostalAddress',
      ...(county ? {} : { addressLocality: figures.place }),
      addressRegion: figures.region,
      addressCountry: 'PL',
    },
  };

  // The figures are a set of data about the place, made of the register.
  const dataNode: Record<string, unknown> = {
    '@type': 'Dataset',
    '@id': `${url}#prices`,
    name: title,
    description: basis,
    url,
    inLanguage: locale,
    isAccessibleForFree: true,
    spatialCoverage: { '@id': `${url}#place` },
    creator: { '@type': 'Organization', name: 'NestLab Tech', url: 'https://nestlab.tech' },
    isBasedOn: 'https://www.geoportal.gov.pl/mapy/rejestr-cen-nieruchomosci/',
  };
  if (figures.period_start && figures.period_end) {
    dataNode.temporalCoverage = `${figures.period_start}/${figures.period_end}`;
  }
  // `priceRange` belongs to a business; a place carries a measured figure as a
  // named property, with its unit.
  if (typeof figures.median_price_per_sqm === 'number') {
    dataNode.variableMeasured = {
      '@type': 'PropertyValue',
      name: 'Median price per square metre',
      value: Math.round(figures.median_price_per_sqm),
      unitText: `${figures.currency || 'PLN'}/m²`,
      measurementTechnique: 'Median of registered notarial sales (Rejestr Cen Nieruchomości)',
    };
  }

  return {
    '@context': 'https://schema.org',
    '@graph': [dataNode, placeNode, breadcrumbNode(url, options.crumbs)],
  };
}

/**
 * Structured data as the text of an inline script.
 *
 * It carries words this site did not write: a listing's title, a street from
 * the register. `</script>` in one of them would close the block and run
 * what follows, so `<` is written as its JSON escape - the same value to a
 * parser, and never a tag to a browser.
 */
export function inlineJsonLd(data: unknown): string {
  return JSON.stringify(data).replace(/</g, '\\u003c');
}
