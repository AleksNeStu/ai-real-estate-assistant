'use client';

import React, { useEffect, useRef } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { HeartButton } from './heart-button';
import { MortgageEstimate } from './MortgageEstimate';
import { CommuteBadge } from '@/components/commute';
import { Card, CardContent } from '@/components/ui/card';
import { useLeadTracking } from '@/hooks/useLeadTracking';
import { formatPrice, isRentalListing, priceCurrency } from '@/lib/format';
import { ListingKindTag } from '@/components/search/listing-kind-tag';
import { cn } from '@/lib/utils';
import type { Property, CommuteTimeResult, CommuteMode } from '@/lib/types';

interface PropertyCardProps {
  property: Property;
  showFavoriteButton?: boolean;
  /** Optional: Commute time data to display on the card */
  commuteData?: CommuteTimeResult | null;
  /** Optional: Whether to show commute time on the card image */
  showCommuteBadge?: boolean;
  /** Optional: Whether to show the inline monthly payment estimate (v5.1). */
  showMortgageEstimate?: boolean;
  /**
   * Whether showing the card records a view of the listing. Off for a card that
   * is a picture of the product (the landing walkthrough), not a visitor looking
   * at a listing - otherwise every landing visit would score a fake view.
   */
  trackView?: boolean;
  /** Optional: extra content under the card body (listing generator, rating). */
  footer?: React.ReactNode;
  className?: string;
}

/**
 * The one property card in the product.
 *
 * Search results, the favourites list and the city overview used to draw
 * their own card, each with its own price format, its own title size and
 * its own copy — the search card even ignored the property's currency and
 * never rendered the photo. This card is the single implementation all
 * three surfaces use.
 */
export function PropertyCard({
  property,
  showFavoriteButton = true,
  commuteData,
  showCommuteBadge = false,
  showMortgageEstimate = true,
  trackView = true,
  footer,
  className,
}: PropertyCardProps) {
  const t = useTranslations('property.card');
  const locale = useLocale();
  const { trackPropertyView } = useLeadTracking();
  const cardRef = useRef<HTMLDivElement | null>(null);
  const stopTrackingRef = useRef<(() => void) | null>(null);

  const title = property.title || t('untitled');
  const currency = priceCurrency(property.currency);
  const isRent = isRentalListing(property);
  const amount = formatPrice(property.price, currency, locale);
  // A rent is a monthly figure; it reads "/mo" and carries no mortgage estimate.
  const price = amount && isRent ? t('perMonth', { price: amount }) : amount;
  const photo = property.images?.[0];
  const heart =
    showFavoriteButton && property.id ? <HeartButton propertyId={property.id} /> : null;
  const commute =
    showCommuteBadge && commuteData && commuteData.duration_seconds > 0 ? commuteData : null;

  // Lead tracking: a property view is only recorded once the card is actually
  // on screen, so a grid of results does not inflate the engagement score.
  // Tracking must never break the page, so every failure is swallowed.
  useEffect(() => {
    const propertyId = property.id;
    if (!propertyId || !trackView) return;

    let observer: IntersectionObserver | null = null;

    const startTracking = () => {
      if (stopTrackingRef.current) return;
      try {
        const { stopTracking } = trackPropertyView(propertyId);
        stopTrackingRef.current = stopTracking;
      } catch {
        // Tracking is best-effort — never break rendering over it.
      }
    };

    if (typeof IntersectionObserver === 'undefined') {
      startTracking();
    } else {
      observer = new IntersectionObserver(
        (entries) => {
          if (entries.some((entry) => entry.isIntersecting)) {
            startTracking();
            observer?.disconnect();
          }
        },
        { threshold: 0.5 }
      );
      if (cardRef.current) {
        observer.observe(cardRef.current);
      } else {
        startTracking();
      }
    }

    return () => {
      observer?.disconnect();
      try {
        stopTrackingRef.current?.();
      } catch {
        // ignore — best-effort telemetry
      }
      stopTrackingRef.current = null;
    };
  }, [property.id, trackPropertyView, trackView]);

  return (
    <Card
      ref={cardRef}
      data-testid="property-card"
      role="article"
      aria-label={title}
      className={cn('lift group flex flex-col overflow-hidden', className)}
    >
      {/* The photo slot is drawn only for a listing that has a photo: a grey
          box that says "Property image" is not information. Without one, the
          heart and the commute time sit in the card body instead. */}
      {photo ? (
        <div className="relative aspect-video w-full bg-muted">
          <img src={photo} alt={title} className="size-full object-cover" loading="lazy" />

          {heart ? <div className="absolute top-2 right-2">{heart}</div> : null}

          {commute ? (
            <div className="absolute bottom-2 left-2">
              <CommuteBadge
                duration={commute.duration_seconds}
                mode={commute.mode as CommuteMode}
                className="bg-background/95 backdrop-blur-sm"
              />
            </div>
          ) : null}
        </div>
      ) : null}

      <CardContent className="flex flex-1 flex-col gap-2 p-6">
        <div className="flex items-start justify-between gap-3">
          {/* The title is data, not copy: a listing name wraps wherever it
              wraps, and the second line often carries one word. Balancing the
              lines keeps the card's two lines even. */}
          <h3 className="font-sans text-lede font-semibold leading-snug tracking-tight text-balance line-clamp-2">
            {title}
          </h3>
          {!photo && heart ? <div className="shrink-0">{heart}</div> : null}
        </div>

        <p className="text-app text-muted-foreground">
          {property.address || [property.city, property.country].filter(Boolean).join(', ')}
        </p>

        {!photo && commute ? (
          <CommuteBadge
            duration={commute.duration_seconds}
            mode={commute.mode as CommuteMode}
            className="self-start"
          />
        ) : null}

        <p className="flex items-baseline gap-2">
          <span className="font-mono text-lede font-semibold tabular-nums tracking-tight">
            {price || t('priceOnRequest')}
          </span>
          <ListingKindTag listing={property} />
        </p>

        {/* Under the price it is worked out from: beside the title it left the
            name of the listing two words of room. */}
        {showMortgageEstimate && property.price && !isRent ? (
          <MortgageEstimate price={property.price} currency={currency} locale={locale} />
        ) : null}

        <p className="text-app text-muted-foreground">
          {[
            property.rooms ? t('beds', { count: property.rooms }) : null,
            property.bathrooms ? t('baths', { count: property.bathrooms }) : null,
            property.area_sqm ? `${property.area_sqm} ${t('areaUnit')}` : null,
          ]
            .filter(Boolean)
            .join(' • ')}
        </p>

        {footer ? <div className="mt-auto space-y-1 pt-2">{footer}</div> : null}
      </CardContent>
    </Card>
  );
}

export default PropertyCard;
