import { extensions } from '../extensions';

const ALL_LOCALES = ['pl', 'en', 'ru', 'de', 'fr', 'es', 'it', 'pt', 'tr', 'uk'] as const;
export type Locale = (typeof ALL_LOCALES)[number];

/** The language of a visitor nobody knows anything about. */
export const defaultLocale: Locale = extensions.defaultLocale ?? 'en';

/** The languages of the site: all of them, unless a distribution speaks fewer. */
export const locales: readonly Locale[] = ALL_LOCALES.filter(
  (locale) =>
    locale === 'en' ||
    locale === defaultLocale ||
    (extensions.locales ?? ALL_LOCALES).includes(locale)
);

/**
 * The locales the interface is maintained in.
 *
 * English, Polish and Russian are the set the product is written for. English is
 * the default the site opens in — the language every provider, every partner
 * and every AI reader understands — while Polish stays the home market: the
 * demo catalogue and the currency still come from it. Russian was brought back
 * to the maintained set on 2026-11-24: it now carries every key, so
 * a new key lands in these three catalogues only.
 *
 * The other seven keep the wording they were given. They still ship: their
 * URLs, their hreflang entries and the language switcher stay, and the merge
 * in `merge.ts` fills whatever they do not carry with the English wording.
 * A feature therefore costs three translations instead of ten.
 */
export const maintainedLocales = ['en', 'pl', 'ru'] as const;

export type MaintainedLocale = (typeof maintainedLocales)[number];

/** The locales that keep their wording and fall back to English. */
export const frozenLocales = locales.filter(
  (locale): locale is Exclude<Locale, MaintainedLocale> =>
    !(maintainedLocales as readonly Locale[]).includes(locale)
);

export const localeNames: Record<Locale, string> = {
  pl: 'Polski',
  en: 'English',
  ru: 'Русский',
  de: 'Deutsch',
  fr: 'Français',
  es: 'Español',
  it: 'Italiano',
  pt: 'Português',
  tr: 'Türkçe',
  uk: 'Українська',
};

export const localeFlags: Record<Locale, string> = {
  pl: '🇵🇱',
  en: '🇬🇧',
  ru: '🇷🇺',
  de: '🇩🇪',
  fr: '🇫🇷',
  es: '🇪🇸',
  it: '🇮🇹',
  pt: '🇵🇹',
  tr: '🇹🇷',
  uk: '🇺🇦',
};

/** RTL locales that require right-to-left layout */
export const rtlLocales: readonly Locale[] = [] as const;

/** Check if a locale uses RTL layout */
export function isRTL(locale: string): boolean {
  return (rtlLocales as readonly string[]).includes(locale);
}

/**
 * Validates if a string is a valid locale
 */
export function isValidLocale(locale: string): locale is Locale {
  return locales.includes(locale as Locale);
}
