'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';

import { ArrowLeft } from 'lucide-react';

import { Ledger, LedgerRow, MutedText, MonoAnnotation } from '@/components/ui/ledger';
import { Breadcrumbs } from '@/components/ui/breadcrumbs';
import { PageHeader } from '@/components/ui/page-header';
import { StatTile } from '@/components/ui/stat-tile';
import { ErrorState, LoadingState } from '@/components/ui/states';

import { ListingMap } from '@/components/map/listing-map';
import { extractMapPoints } from '@/components/search/property-map-utils';
import { HeartButton } from '@/components/property/heart-button';
import { MortgageEstimate } from '@/components/property/MortgageEstimate';
import { NeighborhoodSummary } from '@/components/property/NeighborhoodSummary';
import { PropertyCard } from '@/components/property/property-card';

import { getProperty, getRelatedProperties } from '@/lib/api';
import { ApiError } from '@/lib/api/client';
import { formatPrice, isRentalListing, priceCurrency } from '@/lib/format';
import { lastSearchHref } from '@/lib/last-search';
import type { Crumb } from '@/lib/structured-data';
import type { Property } from '@/lib/types';
import { pageShellClass } from '@/components/ui/page-shell';

interface PropertyViewProps {
  /** The listing's id - the route segment. */
  propertyId: string;
  /**
   * The listing, read on the server.
   *
   * The server already holds it when it rendered the page, so the browser
   * does not have to fetch it again - the page arrives with its content.
   */
  initialProperty?: Property | null;
  /** The comparables, read on the server for the same reason. */
  initialRelated?: Property[];
  /** Where the listing sits in the site. */
  crumbs?: Crumb[];
}

/**
 * One property.
 *
 * The search answers with listings and the card shows them, but a reader who
 * picks one needs more than a card: the price, the numbers of the listing, the
 * neighbourhood in words, and the other listings it competes with. That is
 * this page.
 *
 * The data is public - a visitor who clicks a listing is nobody until they
 * sign in - so the page reads without a session and asks for nothing.
 */
export default function PropertyView({
  propertyId,
  initialProperty,
  initialRelated,
  crumbs = [],
}: PropertyViewProps) {
  const t = useTranslations();
  const tDetails = useTranslations('property.details');
  const tCard = useTranslations('property.card');
  const tNav = useTranslations('nav');
  const locale = useLocale();

  const [property, setProperty] = useState<Property | null>(initialProperty ?? null);
  const [related, setRelated] = useState<Property[]>(initialRelated ?? []);
  const [loading, setLoading] = useState(!initialProperty);
  const [failure, setFailure] = useState<'notFound' | 'loadError' | null>(null);
  // Bumped by the retry, so the load runs again.
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!propertyId) return;
    // The server read the listing already. Only a page that arrives without
    // one - the catalogue was unreachable - reads it here.
    if (initialProperty) return;
    let cancelled = false;

    const load = async () => {
      try {
        setLoading(true);
        setFailure(null);

        const propertyData = await getProperty(propertyId);
        if (cancelled) return;
        setProperty(propertyData);

        // The comparables are a bonus: a failure there must not empty the
        // page, so it is swallowed and the section simply stays out.
        try {
          const relatedData = await getRelatedProperties(propertyId, 3);
          if (!cancelled) setRelated(relatedData.properties || []);
        } catch {
          if (!cancelled) setRelated([]);
        }
      } catch (err) {
        // "Not found" is said only when the catalogue said 404; anything
        // else is a failure to read, and the reader can try again.
        if (!cancelled) {
          setFailure(err instanceof ApiError && err.status === 404 ? 'notFound' : 'loadError');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void load();
    return () => {
      cancelled = true;
    };
  }, [propertyId, initialProperty, attempt]);

  // Back to the search the visitor came from, with its question.
  const [searchHref, setSearchHref] = useState(`/${locale}/search`);
  useEffect(() => {
    setSearchHref(lastSearchHref(locale));
  }, [locale]);

  const backLink = (
    <Link
      href={searchHref}
      className="inline-flex items-center gap-2 text-app text-muted-foreground underline underline-offset-4"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden />
      {tDetails('backToSearch')}
    </Link>
  );

  if (loading) {
    return (
      <div className={pageShellClass('page', true)}>
        <LoadingState />
      </div>
    );
  }

  if (failure || !property) {
    const notFound = failure === 'notFound' || (!failure && !property);
    return (
      <div className={pageShellClass('page', true)}>
        <ErrorState
          title={notFound ? tDetails('notFound') : tDetails('loadError')}
          onRetry={notFound ? undefined : () => setAttempt((value) => value + 1)}
          retryLabel={t('error.retry')}
        />
        <div className="mt-6">{backLink}</div>
      </div>
    );
  }

  const rental = isRentalListing(property);
  const currency = priceCurrency(property.currency);
  const title = property.title || tCard('untitled');
  const price = formatPrice(property.price, currency, locale);
  // The address already names the district, the city and the country; it is
  // said once. A listing without one is located by its city.
  const location =
    property.address ||
    [property.district, property.city, property.country].filter(Boolean).join(', ');

  const stated = (value: string | number | null | undefined) =>
    value ? String(value) : tDetails('notProvided');

  const facts = [
    property.property_type
      ? { label: tDetails('propertyType'), value: property.property_type }
      : null,
    property.listing_type ? { label: tDetails('listingType'), value: property.listing_type } : null,
    property.rooms ? { label: tDetails('rooms'), value: String(property.rooms) } : null,
    // The facts a buyer asks about first are listed even when the source is
    // silent: a missing line would read as "nothing to say here".
    { label: tDetails('bathrooms'), value: stated(property.bathrooms) },
    property.area_sqm ? { label: tDetails('area'), value: `${property.area_sqm} m²` } : null,
    property.floor !== undefined && property.floor !== null
      ? { label: tDetails('floor'), value: String(property.floor) }
      : null,
    property.total_floors
      ? { label: tDetails('totalFloors'), value: String(property.total_floors) }
      : null,
    { label: tDetails('yearBuilt'), value: stated(property.year_built) },
    { label: tDetails('energyRating'), value: stated(property.energy_rating) },
  ].filter((fact): fact is { label: string; value: string } => fact !== null);

  const features = [
    property.has_parking ? tDetails('parking') : null,
    property.has_garden ? tDetails('garden') : null,
    property.has_pool ? tDetails('pool') : null,
    property.has_garage ? tDetails('garage') : null,
    property.has_bike_room ? tDetails('bikeRoom') : null,
    property.has_elevator ? tDetails('elevator') : null,
  ].filter((feature): feature is string => Boolean(feature));

  // A price per m² is a sale's number; a rent divided by its area is not
  // a figure anyone quotes.
  const pricePerSqm =
    !rental && property.price_per_sqm
      ? formatPrice(property.price_per_sqm, currency, locale)
      : !rental && property.price && property.area_sqm
        ? formatPrice(Math.round(property.price / property.area_sqm), currency, locale)
        : null;

  const listedOn = property.scraped_at ? formatDate(property.scraped_at, locale) : null;
  const sourceName = property.source_platform || tDetails('source');

  return (
    <div className={pageShellClass('page', true)}>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        {crumbs.length ? <Breadcrumbs crumbs={crumbs} label={tNav('breadcrumb')} /> : null}
        {backLink}
      </div>

      <PageHeader
        title={title}
        description={location || undefined}
        actions={property.id ? <HeartButton propertyId={property.id} /> : undefined}
      />

      <div className="mt-8 grid gap-10 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="space-y-8">
          <div className="flex flex-wrap gap-x-10 gap-y-6" data-testid="listing-stats">
            <StatTile
              value={
                price ? (rental ? tCard('perMonth', { price }) : price) : tCard('priceOnRequest')
              }
              label={rental ? tDetails('rent') : tDetails('price')}
            />
            {pricePerSqm ? (
              <StatTile value={pricePerSqm} label={tDetails('pricePerSqm')} />
            ) : null}
            {property.rooms ? (
              <StatTile value={String(property.rooms)} label={tDetails('rooms')} />
            ) : null}
            {property.area_sqm ? (
              <StatTile value={`${property.area_sqm} m²`} label={tDetails('area')} />
            ) : null}
          </div>

          {!rental && property.price ? (
            <MortgageEstimate
              price={property.price}
              currency={currency}
              listingType={property.listing_type}
              locale={locale}
            />
          ) : null}

          {property.images?.[0] ? (
            <div className="aspect-video w-full overflow-hidden rounded-lg bg-muted">
              <img
                src={property.images[0]}
                alt={title}
                className="size-full object-cover"
                loading="lazy"
              />
            </div>
          ) : null}

          {typeof property.latitude === 'number' && typeof property.longitude === 'number' ? (
            <div className="h-80 overflow-hidden rounded-lg border border-border">
              <ListingMap
                title={title}
                points={extractMapPoints([{ property, score: 1 }])}
                testId="property-map-frame"
              />
            </div>
          ) : null}

          <NeighborhoodSummary
            city={property.city}
            neighborhood={property.neighborhood ?? property.district}
            propertyType={property.property_type}
            rooms={property.rooms}
            area_sqm={property.area_sqm}
            language={locale}
          />

          {property.description ? (
            <section className="space-y-3">
              <h2 className="text-h3 font-semibold text-foreground">{tDetails('description')}</h2>
              <p className="max-w-measure text-body leading-relaxed text-foreground">
                {property.description}
              </p>
            </section>
          ) : null}

          {features.length > 0 ? (
            <section className="space-y-3">
              <h2 className="text-h3 font-semibold text-foreground">{tDetails('amenities')}</h2>
              <p className="text-app text-foreground">{features.join(' · ')}</p>
            </section>
          ) : null}
        </div>

        <aside className="space-y-6">
          {facts.length > 0 ? (
            <section className="space-y-3">
              <h2 className="text-h3 font-semibold text-foreground">{tDetails('facts')}</h2>
              <Ledger>
                {facts.map((fact) => (
                  <LedgerRow key={fact.label} className="grid-cols-[auto_minmax(0,1fr)] py-2.5 text-app">
                    <MutedText>{fact.label}</MutedText>
                    <MonoAnnotation className="text-right">{fact.value}</MonoAnnotation>
                  </LedgerRow>
                ))}
              </Ledger>
            </section>
          ) : null}

          {/* The evidence: where the listing comes from and when it was read. */}
          <p className="text-annot text-muted-foreground" data-testid="listing-evidence">
            {tDetails('sourceLabel')}{' '}
            {property.source_url ? (
              <a
                href={property.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-foreground underline underline-offset-4"
              >
                {sourceName}
                <span aria-hidden> ↗</span>
              </a>
            ) : (
              <span className="text-foreground">{sourceName}</span>
            )}
            {listedOn ? (
              <>
                {' · '}
                {tDetails('readOn')} <span className="font-mono">{listedOn}</span>
              </>
            ) : null}
          </p>
        </aside>
      </div>

      {related.length > 0 ? (
        <section className="mt-12 space-y-4">
          <h2 className="text-h3 font-semibold text-foreground">{tDetails('related')}</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {related.map((item) => (
              <PropertyCard key={item.id} property={item} />
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}

/** A date the catalogue wrote, in the reader's locale; nothing when unreadable. */
function formatDate(value: string, locale: string): string | null {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  try {
    return new Intl.DateTimeFormat(locale, { dateStyle: 'medium' }).format(date);
  } catch {
    return date.toISOString().slice(0, 10);
  }
}
