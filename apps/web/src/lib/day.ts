/** Days without a time: `YYYY-MM-DD`, as a calendar on the wall has them. */

import { resolveLocale } from './format';

/** The day it is on this computer. */
export function localDay(now = new Date()): string {
  const two = (part: number) => String(part).padStart(2, '0');
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

/** The day `count` days after today. */
export function dayAhead(count: number, now = new Date()): string {
  return localDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() + count));
}

/** A day in the words of the reader. It is the same day wherever they are. */
export const dayInWords = (
  day: string,
  locale: string,
  dateStyle: 'full' | 'long' = 'full'
): string =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString(resolveLocale(locale), {
    dateStyle,
    timeZone: 'UTC',
  });

/** A moment, by the clock of the reader. */
export const momentInWords = (moment: string, locale: string): string =>
  new Date(moment).toLocaleString(resolveLocale(locale), {
    dateStyle: 'medium',
    timeStyle: 'short',
  });
