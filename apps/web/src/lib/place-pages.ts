import type { Metadata } from 'next';

import { LOCALES, languageAlternates } from '@/lib/metadata';
import { absoluteUrl } from '@/lib/site';

/**
 * Two sites of one owner can publish the same place pages. A search engine shows one of the
 * copies and picks it itself, so the other site is named here as the original.
 *
 * `PLACE_PAGES_ORIGIN` is its address and `PLACE_PAGES_LOCALES` the languages it has the pages
 * in. Both are read at runtime: the image of a deployment stays the same.
 */
function original(): { origin: string; locales: string[] } | null {
  const origin = process.env.PLACE_PAGES_ORIGIN?.trim().replace(/\/+$/, '');
  if (!origin) return null;
  const locales = (process.env.PLACE_PAGES_LOCALES ?? '').split(',').map((name) => name.trim());
  return { origin, locales: LOCALES.filter((locale) => locales.includes(locale)) };
}

/** Whether the place pages of this deployment are the ones to index. */
export const ownsPlacePages = (): boolean => original() === null;

/** The original of a place page, and its translations. */
export function placeAlternates(
  locale: string,
  path: string
): NonNullable<Metadata['alternates']> & { canonical: string; languages?: Record<string, string> } {
  const other = original();
  if (other?.locales.some((name) => name === locale)) {
    return { canonical: `${other.origin}/${locale}${path}` };
  }
  const languages = languageAlternates(path);
  if (other) {
    // A copy is no translation: only the pages that are their own original stay in the cluster.
    const copies = other.locales.map((name) => languages[name]);
    for (const [name, url] of Object.entries(languages)) {
      if (copies.includes(url)) delete languages[name];
    }
  }
  return { canonical: absoluteUrl(`/${locale}${path}`), languages };
}
