import { inWords } from '@/lib/valuation-slug';
import type { PlaceFigures } from '@/lib/api/places';

type County = (key: 'county', values: { name: string }) => string;

// The districts the catalogue calls by an English name.
const IN_POLISH: Record<string, string> = {
  'Old Town': 'Stare Miasto',
  'Main Town': 'Główne Miasto',
  'Market Square': 'Rynek',
};

/** A district by its English name on an English page, and by its own name on any other. */
export const districtName = (name: string, locale: string): string =>
  locale === 'en' ? name : (IN_POLISH[name] ?? name);

/** What a page calls its place: "Kazimierz, Kraków", "Skawina", "powiat krakowski". */
export function placeName(
  t: County,
  locale: string,
  { kind, place, district }: Pick<PlaceFigures, 'kind' | 'place' | 'district'>
): string {
  if (kind === 'county') return t('county', { name: place });
  return district ? `${districtName(district, locale)}, ${place}` : place;
}

/** The same at the head of a line. */
export const atTheHead = (name: string): string => name.charAt(0).toUpperCase() + name.slice(1);

/** "OSIEDLE PRZY ARCE, 11, KRAKÓW" of the register as a person writes it. */
export function writtenAddress(address: string): string {
  return inWords(address).replace(/, (?=\d)/, ' ');
}
