'use client';

import { Heart, ExternalLink, BedDouble, Maximize, MapPin } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { formatCompactPrice, formatPrice, isRentalListing, priceCurrency } from '@/lib/format';

import type { PropertyMapPoint } from './property-map-utils';

interface PropertyMapPopupProps {
  point: PropertyMapPoint;
  onViewDetails?: (id: string) => void;
  onToggleFavorite?: (id: string) => void;
  isFavorited?: boolean;
}

/**
 * The price in the currency the listing is priced in.
 *
 * The popup used to print a dollar sign in front of every amount, so a
 * listing in Polish zloty was shown in dollars.
 */
function renderPrice(
  price: number | undefined,
  currency: string | undefined,
  locale: string,
  priceOnRequest: string,
  perMonth?: (amount: string) => string
): string {
  if (price === undefined) return priceOnRequest;
  // A listing that names no currency is in the catalogue's, never in dollars.
  const resolved = priceCurrency(currency);
  const amount =
    price >= 1000000
      ? formatCompactPrice(price, resolved, locale)
      : formatPrice(price, resolved, locale);
  return perMonth ? perMonth(amount) : amount;
}

export function PropertyMapPopup({
  point,
  onViewDetails,
  onToggleFavorite,
  isFavorited = false,
}: PropertyMapPopupProps) {
  const t = useTranslations('property');
  const locale = useLocale();
  const handleViewDetails = () => {
    onViewDetails?.(point.id);
  };

  const handleToggleFavorite = (e: React.MouseEvent) => {
    e.stopPropagation();
    onToggleFavorite?.(point.id);
  };

  return (
    <div className="min-w-55 max-w-70" role="dialog" aria-label={point.title || t('details.title')}>
      {/* Content */}
      <div className="p-3 space-y-2">
        {/* Title */}
        <h4 className="font-semibold text-app line-clamp-1">{point.title || t('card.untitled')}</h4>

        {/* Location */}
        <div className="flex items-center gap-1 text-annot text-muted-foreground">
          <MapPin className="h-3 w-3" />
          <span className="line-clamp-1">
            {[point.city, point.country].filter(Boolean).join(', ') ||
              t('card.locationUnavailable')}
          </span>
        </div>

        {/* Price */}
        <div className="text-lede font-bold text-primary">
          {renderPrice(
            point.price,
            point.currency,
            locale,
            t('card.priceOnRequest'),
            isRentalListing(point) ? (amount) => t('card.perMonth', { price: amount }) : undefined
          )}
        </div>

        {/* Specs */}
        <div className="flex items-center gap-3 text-annot text-muted-foreground">
          {point.rooms !== undefined && (
            <div className="flex items-center gap-1">
              <BedDouble className="h-3 w-3" />
              <span>{t('card.beds', { count: point.rooms })}</span>
            </div>
          )}
          {point.area_sqm !== undefined && (
            <div className="flex items-center gap-1">
              <Maximize className="h-3 w-3" />
              <span>{point.area_sqm} m²</span>
            </div>
          )}
          {point.property_type && <span className="capitalize">{point.property_type}</span>}
        </div>

        {/* Price per sqm */}
        {point.price_per_sqm !== undefined && (
          <div className="text-annot text-muted-foreground">
            {formatPrice(point.price_per_sqm, priceCurrency(point.currency), locale)}/m²
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center gap-2 pt-2 border-t border-border">
          {onViewDetails && (
            <Button
              size="sm"
              onClick={handleViewDetails}
              className="h-7 flex-1 gap-1 px-2 text-annot"
            >
              <ExternalLink className="h-3 w-3" />
              {t('card.viewDetails')}
            </Button>
          )}
          {onToggleFavorite && (
            <Button
              type="button"
              variant="outline"
              size="icon"
              onClick={handleToggleFavorite}
              className={[
                'size-7',
                isFavorited ? 'border-destructive/30 bg-destructive/10 text-destructive' : '',
              ].join(' ')}
              aria-label={isFavorited ? t('card.removeFromFavorites') : t('card.addToFavorites')}
            >
              <Heart className={['h-4 w-4', isFavorited ? 'fill-current' : ''].join(' ')} />
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

// Export a function to generate HTML for Mapbox popup (since Mapbox uses HTML strings).
// The copy is passed in because this function is not a component and cannot call
// useTranslations itself.
export function generatePopupHTML(
  point: PropertyMapPoint,
  copy: {
    priceOnRequest: string;
    untitled: string;
    locationUnavailable: string;
    beds: string;
    locale: string;
    /** "{price} /mo" with the amount filled in - for a rent. */
    perMonth?: (amount: string) => string;
  }
): string {
  const price = (value: number | undefined): string =>
    renderPrice(
      value,
      point.currency,
      copy.locale,
      copy.priceOnRequest,
      isRentalListing(point) ? copy.perMonth : undefined
    );

  const specs = [
    point.rooms !== undefined ? `${point.rooms} ${copy.beds}` : null,
    point.area_sqm !== undefined ? `${point.area_sqm} m²` : null,
    point.property_type ? point.property_type : null,
  ]
    .filter(Boolean)
    .join(' • ');

  return `
    <div style="min-width:180px;max-width:240px;font-family:inherit;">
      <div style="padding:8px;">
        <div style="font-weight:600;font-size:14px;margin-bottom:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
          ${point.title || copy.untitled}
        </div>
        <div style="font-size:12px;color:hsl(var(--muted-foreground));margin-bottom:4px;">
          ${[point.city, point.country].filter(Boolean).join(', ') || copy.locationUnavailable}
        </div>
        <div style="font-size:18px;font-weight:700;color:hsl(var(--chart-1-ink));margin-bottom:4px;">
          ${price(point.price)}
        </div>
        ${specs ? `<div style="font-size:12px;color:hsl(var(--muted-foreground));margin-bottom:4px;">${specs}</div>` : ''}
        ${point.price_per_sqm !== undefined ? `<div style="font-size:11px;color:hsl(var(--muted-foreground));">${formatPrice(point.price_per_sqm, priceCurrency(point.currency), copy.locale)}/m²</div>` : ''}
      </div>
    </div>
  `;
}
