/**
 * The link to one valuation.
 *
 * WHY A VALUATION NEEDS A LINK
 *
 * The interactive valuation page answers in the browser: the reader types an
 * address, the register answers, and the answer dies with the tab. It cannot
 * be shared, it cannot be indexed, and it carries no structured data - so the
 * one surface the site earns impressions on cannot send a visitor anywhere.
 *
 * A link fixes that: the same address produces the same link, so the answer
 * can be sent to somebody, bookmarked, and read by a crawler that never runs
 * the JavaScript.
 *
 * WHY THE SLUG IS ASCII
 *
 * The slug is folded to ASCII on purpose. A URL with diacritics in it has two
 * spellings - the encoded one and the decoded one - and a canonical that names
 * one of them while a crawler arrives with the other is a page that competes
 * with itself. The register folds the case and the diacritics of every street
 * before it compares, so "mysliwska" finds what "Myśliwska" would have found.
 *
 * It folds nothing else. "ł" is a letter and not an "l" with a mark, and a
 * space, a hyphen and a dot are three characters, so the link writes those in
 * a way that can be read back: `_l`, `-`, `_h`, `_d`. A link that lost them
 * answered Długa in Kraków with the whole city.
 *
 * The display name comes back from the register - its sales carry the address
 * as it is written there - so the page shows "Myśliwska" even though the link
 * says "mysliwska".
 *
 * WHY THE PERIOD IS NOT IN THE LINK
 *
 * The register moves: the same address is compared with a different set of
 * sales next month. A link that carried the period would freeze the answer -
 * and it would do it by pointing at a page whose content no longer matches
 * the URL, because the register behind it has moved on. So the link names the
 * PLACE, and the page states the period it used. One place, one link, always.
 */

/** The place a valuation is about. */
export interface ValuationSubject {
  city: string;
  street?: string | null;
  area_sqm?: number | null;
  rooms?: number | null;
}

/**
 * The separator between the parts of a slug.
 *
 * `~` is an unreserved character in a URI (RFC 3986), so it needs no percent
 * encoding and survives in an address bar as it is. Every other candidate -
 * `-`, `_`, `.` - occurs inside a street name, and a separator that occurs
 * inside its own data cannot be decoded unambiguously.
 */
const SEPARATOR = '~';

/** The part that stands for a number the reader did not give. */
const ABSENT = 'x';

/**
 * The letters that do not decompose into a base letter and a combining mark.
 *
 * `ó` decomposes (`o` + acute) and is handled by the general rule below, but
 * `ł` is a letter of its own: NFD leaves it alone, and without this table it
 * would be dropped as a non-ASCII character - "Łódź" would become "odz".
 */
const TRANSLITERATIONS: Record<string, string> = {
  ł: 'l',
  Ł: 'l',
  đ: 'd',
  Đ: 'd',
  ð: 'd',
  Ð: 'd',
  ø: 'o',
  Ø: 'o',
  æ: 'ae',
  Æ: 'ae',
  œ: 'oe',
  Œ: 'oe',
  ß: 'ss',
  ẞ: 'ss',
  þ: 'th',
  Þ: 'th',
};

/** Fold a name to its ASCII form: no case, no diacritics, no punctuation. */
export function foldToAscii(value: string): string {
  const transliterated = value.replace(
    /[łŁđĐðÐøØæÆœŒßẞþÞ]/g,
    (character) => TRANSLITERATIONS[character] ?? character
  );
  return transliterated
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();
}

/** What the register compares and a folded word would lose, as a slug writes it. */
const KEPT: Record<string, string> = { ł: '_l', '-': '_h', '.': '_d' };
const READ: Record<string, string> = { _l: 'ł', _h: '-', _d: '.' };

/**
 * One part of a slug: the folded text, with a dash for a space and for
 * everything the register does not write in a name.
 */
export function normalizeAddressPart(value: string): string {
  const kept = value
    .replace(/_/g, ' ')
    .replace(/^[\s.-]+|[\s.-]+$/g, '')
    .toLowerCase()
    .replace(/[ł.-]/g, (character) => KEPT[character]);
  return foldToAscii(kept)
    .replace(/[^a-z0-9_]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

/** The name a part of a slug was made from, as the register can compare it. */
function readAddressPart(part: string): string {
  return part.replace(/-/g, ' ').replace(/_[lhd]/g, (mark) => READ[mark]);
}

/** A number as it goes into a slug: the rounded value, or the absent mark. */
function numericPart(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return ABSENT;
  const rounded = Math.round(value);
  return rounded > 0 ? String(rounded) : ABSENT;
}

/**
 * The link of one valuation.
 *
 * The same subject always produces the same slug, and a slug always decodes
 * back to the subject it was made from.
 */
export function encodeValuationSlug(subject: ValuationSubject): string {
  const city = normalizeAddressPart(subject.city ?? '');
  if (!city) return '';
  const street = normalizeAddressPart(subject.street ?? '');
  return [city, street, numericPart(subject.area_sqm), numericPart(subject.rooms)].join(SEPARATOR);
}

/**
 * The subject a slug names.
 *
 * Returns `null` for a slug that is not one: a slug with the wrong number of
 * parts, an empty city, or a part that claims to be a number and is not.
 * A page that cannot name its place is a 404, not a guess.
 */
export function decodeValuationSlug(slug: string): ValuationSubject | null {
  if (!slug) return null;
  const parts = slug.split(SEPARATOR);
  if (parts.length !== 4) return null;

  const [city, street, area, rooms] = parts;
  if (!city) return null;

  const subject: ValuationSubject = {
    city: readAddressPart(city),
    street: street ? readAddressPart(street) : null,
  };

  if (area !== ABSENT) {
    const parsed = Number(area);
    if (!Number.isFinite(parsed) || parsed <= 0) return null;
    subject.area_sqm = parsed;
  }

  if (rooms !== ABSENT) {
    const parsed = Number(rooms);
    if (!Number.isFinite(parsed) || parsed <= 0) return null;
    subject.rooms = parsed;
  }

  return subject;
}

/** The path of the page that answers for a slug. */
export function valuationPath(locale: string, slug: string): string {
  return `/${locale}/valuation/${slug}`;
}

type FormValue = string | string[] | undefined;

/** The one value of a field, without the spaces around it. */
const fieldOf = (value: FormValue): string =>
  ((Array.isArray(value) ? value[0] : value) ?? '').trim().slice(0, 80);

/**
 * The flat an address form names, or nothing when it names no place.
 *
 * People write "ul. Długa 5/12". The register keeps the name of the street, so
 * the word before it and the number after it are left out.
 */
export function subjectOfForm(form: {
  city?: FormValue;
  street?: FormValue;
  area?: FormValue;
}): ValuationSubject | null {
  const city = fieldOf(form.city);
  const street = fieldOf(form.street)
    .replace(/^(ul\.\s*|ul\s+|ulica\s+)/i, '')
    .replace(/\s+\d+\s*[a-z]?(\s*(\/|m\.?|lok\.?)\s*\d+[a-z]?)?$/i, '');
  if (!normalizeAddressPart(city) || !normalizeAddressPart(street)) return null;

  const area = Number(fieldOf(form.area).replace(',', '.'));
  return Number.isFinite(area) && area > 0 ? { city, street, area_sqm: area } : { city, street };
}

/** "DŁUGA" and "długa" as a person writes them: "Długa". */
export const inWords = (name: string): string =>
  name
    .toLowerCase()
    .replace(
      /(^|[\s.(-])(\p{L})/gu,
      (_, before: string, letter: string) => before + letter.toUpperCase()
    );

/**
 * The address of a valuation as it is written, not as the link folds it.
 *
 * The sales carry it in the register's own spelling ("DŁUGA, 60, KRAKÓW"). A
 * name none of them has keeps the letters of the link.
 */
export function spelledAddress(
  subject: ValuationSubject,
  sales: readonly { address: string }[] = []
): string {
  const written = sales.map(({ address }) => address.split(',').map((part) => part.trim()));
  const spelled = (name: string, candidates: string[]) =>
    inWords(candidates.find((found) => foldToAscii(found) === foldToAscii(name)) ?? name);

  const city = spelled(
    subject.city,
    written.map((parts) => parts[parts.length - 1])
  );
  if (!subject.street) return city;
  return `${spelled(
    subject.street,
    written.map(([street]) => street)
  )}, ${city}`;
}
