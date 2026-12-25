/**
 * Price and number formatting for the surfaces that show money.
 *
 * The card used to hard-code a dollar sign in front of every price, so a
 * property listed in Polish zloty was displayed in dollars while the
 * mortgage estimate next to it used the property's own currency.
 */

/**
 * The currency of a price that does not name its own.
 *
 * One rule for every surface: a listing's own currency first, then the
 * currency of the deployment's catalogue. The surfaces used to fall back on
 * their own - the list to USD, the map to PLN, the valuation to EUR - so one
 * listing could read in two currencies on the same screen. The demo's
 * catalogue is Polish; a deployment on another market sets
 * NEXT_PUBLIC_DEFAULT_CURRENCY.
 */
export const DEFAULT_CURRENCY: string = (
  process.env.NEXT_PUBLIC_DEFAULT_CURRENCY || 'PLN'
).toUpperCase();

/** The currency a price is shown in: its own, or the deployment's. */
export function priceCurrency(currency?: string | null): string {
  const value = (currency || '').trim().toUpperCase();
  return value || DEFAULT_CURRENCY;
}

/**
 * Whether a listing's price is a monthly rent rather than a purchase price.
 *
 * A rent and a sale price are different quantities: a rent carries "/mo",
 * has no mortgage estimate and never enters a price-per-m² average of sales.
 */
export function isRentalListing(listing?: { listing_type?: string | null } | null): boolean {
  const type = (listing?.listing_type || '').toLowerCase();
  return type === 'rent' || type === 'room' || type === 'sublease';
}

const FALLBACK_LOCALES: Record<string, string> = {
  pl: 'pl-PL',
  en: 'en-US',
  ru: 'ru-RU',
  de: 'de-DE',
  fr: 'fr-FR',
  es: 'es-ES',
  it: 'it-IT',
  pt: 'pt-PT',
  tr: 'tr-TR',
  uk: 'uk-UA',
};

export function resolveLocale(locale?: string): string {
  if (!locale) return 'en-US';
  const known = FALLBACK_LOCALES[locale];
  if (known) return known;
  try {
    // The first part of any address arrives here, `/openapi.json` too, and Intl throws on it.
    return Intl.getCanonicalLocales(locale)[0] ?? 'en-US';
  } catch {
    return 'en-US';
  }
}

/**
 * Formats an amount in the property's own currency.
 *
 * Returns an empty string for missing or invalid values so the caller can
 * decide what to render instead.
 */
export function formatPrice(value?: number | null, currency = 'USD', locale = 'en-US'): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '';
  const resolved = resolveLocale(locale);
  try {
    return new Intl.NumberFormat(resolved, {
      style: 'currency',
      currency,
      maximumFractionDigits: 0,
    }).format(value);
  } catch {
    // An unknown currency code must not take the price down with it.
    return `${new Intl.NumberFormat(resolved).format(value)} ${currency}`;
  }
}

/**
 * Short form for map popups and tight spaces: 1 250 000 -> 1.3M.
 *
 * The currency is the listing's own, and the placement of the symbol is the
 * locale's: Polish reads "300 tys. zł", English "PLN 300K".
 */
export function formatCompactPrice(
  value?: number | null,
  currency = 'USD',
  locale = 'en-US'
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '';
  const resolved = resolveLocale(locale);
  try {
    return new Intl.NumberFormat(resolved, {
      style: 'currency',
      currency,
      notation: 'compact',
      // The currency style asks for two decimals by default. The compact
      // notation has no room for them, so without this the same price reads
      // "$300K" on one runtime and "$300.0K" on another - the filters of
      // the map carried both spellings into the tests.
      minimumFractionDigits: 0,
      maximumFractionDigits: 1,
    }).format(value);
  } catch {
    // An unknown currency code must not take the price down with it.
    return `${new Intl.NumberFormat(resolved).format(value)} ${currency}`;
  }
}

/**
 * The money shape the calculators print.
 *
 * The amount is in the deployment's currency (the calculators take no
 * currency of their own), whole units, with the sign the currency format
 * puts in front: "-PLN 1,200", "-1 200 zł" - never a dollar sign the
 * deployment does not trade in.
 */
export function formatSignedMoney(
  value?: number | null,
  currency: string = DEFAULT_CURRENCY,
  locale = 'en-US'
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '';
  const resolved = resolveLocale(locale);
  try {
    return new Intl.NumberFormat(resolved, {
      style: 'currency',
      currency,
      maximumFractionDigits: 0,
    }).format(Math.round(value) === 0 ? 0 : value);
  } catch {
    return `${new Intl.NumberFormat(resolved, { maximumFractionDigits: 0 }).format(value)} ${currency}`;
  }
}

/**
 * The label of a map pin: the price the row next to it shows.
 *
 * A pin is a small space, so the price is shortened - but it must stay the
 * SAME price, not a rounded one. The landing's hero used to print the number
 * in thousands with no magnitude check, so 322 000 zł read as "322k" and
 * 4 100 zł read as "4k" while the row underneath said "4 100 zł". The first
 * fix carried the currency into the chip ("PLN 2.1K") - which still states a
 * DIFFERENT price: a 2 100 zł listing reads as 2.1K.
 *
 * So the pin follows the map's own rule, the one the search popup already
 * uses: the exact price, and the compact form only for the prices that are
 * genuinely too long for a chip. One price, one spelling.
 */
export function formatMapPinPrice(
  value?: number | null,
  currency = 'PLN',
  locale = 'pl-PL'
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  if (value < 1_000_000) return formatPrice(value, currency, locale);
  // Two digits after the point: 1 109 467 zł is 1.11M, not "1M".
  try {
    return new Intl.NumberFormat(resolveLocale(locale), {
      style: 'currency',
      currency,
      notation: 'compact',
      // Said outright: engines disagree on the default ("2M" or "2.00M"), and the
      // server and the browser have to print the same price.
      minimumFractionDigits: 0,
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    return formatCompactPrice(value, currency, locale) || '—';
  }
}
