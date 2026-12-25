import { formatCompactPrice, formatPrice, formatSignedMoney, resolveLocale } from '../format';

/**
 * The Intl API puts a non-breaking space between a currency code and its
 * amount. The tests read the labels the way a screen reader reads them,
 * where that space is a space.
 */
const readable = (value: string): string => value.replace(/\u00a0/g, ' ');

describe('formatCompactPrice', () => {
  it('shortens an English price in dollars', () => {
    expect(formatCompactPrice(300000, 'USD', 'en')).toBe('$300K');
  });

  it('shortens an English price in zloty', () => {
    expect(readable(formatCompactPrice(300000, 'PLN', 'en'))).toBe('PLN 300K');
  });

  it('keeps one decimal when the number needs it', () => {
    expect(readable(formatCompactPrice(1250000, 'PLN', 'en'))).toBe('PLN 1.3M');
  });

  it('writes a Polish price the Polish way', () => {
    expect(readable(formatCompactPrice(300000, 'PLN', 'pl'))).toBe('300 tys. zł');
  });

  it('never pads a whole number with a zero', () => {
    // The currency style asks for two decimals by default. The compact
    // notation has no room for them, and the runtimes disagree about
    // whether to pad - "PLN 300K" on one, "PLN 300.0K" on another. The filters
    // of the map carried both spellings into the tests.
    expect(formatCompactPrice(300000, 'USD', 'en')).not.toContain('.0');
    expect(formatCompactPrice(300000, 'PLN', 'en')).not.toContain('.0');
  });

  it('returns an empty string for a missing price', () => {
    expect(formatCompactPrice(undefined)).toBe('');
    expect(formatCompactPrice(null)).toBe('');
  });
});

describe('formatSignedMoney', () => {
  it('keeps the sign outside the currency symbol', () => {
    // "$-1,200" is a shape no locale prints.
    expect(readable(formatSignedMoney(-1200))).toBe('-PLN 1,200');
  });

  it('prints a positive amount the way it always has', () => {
    expect(readable(formatSignedMoney(1200))).toBe('PLN 1,200');
  });

  it('prints zero as zero', () => {
    expect(readable(formatSignedMoney(0))).toBe('PLN 0');
  });

  it('rounds the cents away, the way the calculators do', () => {
    expect(readable(formatSignedMoney(-1200.41))).toBe('-PLN 1,200');
  });

  it('returns an empty string for a missing amount', () => {
    expect(readable(formatSignedMoney(undefined))).toBe('');
    expect(readable(formatSignedMoney(null))).toBe('');
  });
});

describe('formatPrice', () => {
  it('writes a full price in the currency of the listing', () => {
    expect(readable(formatPrice(620000, 'PLN', 'en'))).toBe('PLN 620,000');
  });

  it('survives an unknown currency', () => {
    expect(readable(formatPrice(1000, 'XXXX', 'en'))).toContain('1,000');
  });

  it('returns an empty string for a missing price', () => {
    expect(formatPrice(undefined)).toBe('');
  });
});

describe('the currency rule', () => {
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const { priceCurrency, isRentalListing, DEFAULT_CURRENCY } = require('../format');

  it('uses the listing currency, else the deployment currency', () => {
    expect(priceCurrency('eur')).toBe('EUR');
    expect(priceCurrency(undefined)).toBe(DEFAULT_CURRENCY);
    expect(priceCurrency('')).toBe(DEFAULT_CURRENCY);
    expect(DEFAULT_CURRENCY).toBe('PLN');
  });

  it('tells a rent from a sale', () => {
    expect(isRentalListing({ listing_type: 'rent' })).toBe(true);
    expect(isRentalListing({ listing_type: 'room' })).toBe(true);
    expect(isRentalListing({ listing_type: 'sale' })).toBe(false);
    expect(isRentalListing({})).toBe(false);
    expect(isRentalListing(null)).toBe(false);
  });
});

describe('resolveLocale', () => {
  it('answers in English for an address that is no language', () => {
    // `/openapi.json` reaches the page as its locale before the page says 404.
    expect(resolveLocale('openapi.json')).toBe('en-US');
    expect(() => new Intl.NumberFormat(resolveLocale('openapi.json'))).not.toThrow();
  });

  it('keeps a language tag it has no territory for', () => {
    expect(resolveLocale('pl')).toBe('pl-PL');
    expect(resolveLocale('nl')).toBe('nl');
  });
});
