'use client';

import { useTranslations } from 'next-intl';

/**
 * How the register worked a price out, in the language of the page.
 *
 * The server says it in English sentences, which the assistant and the API read
 * too. The page knows each of them by its shape and says it in its own words. A
 * sentence it does not know stays as it came; a test reads the server's source,
 * so a new one is noticed there.
 */

const COUNTY = /^county (.+), voivodeship (.+)$/;

/**
 * The sentence of the server, the key of ours and what its gaps are called. No key: the
 * page already shows it.
 */
const NOTES: Array<[shape: RegExp, key: string | null, ...names: string[]]> = [
  [/^Based on \d+ registered sale\(s\) between \S+ and \S+\.$/, null],
  [/^The register holds \d+ registered sale\(s\) between \S+ and \S+ for this place\.$/, null],
  [/^Secondary market only \(.+\)\.$/, 'secondary'],
  [/^No sales on the .+ market; every registered sale was used\.$/, 'everyMarket'],
  [/^Every registered sale was used - the place has no sales of its own market\.$/, 'everyMarket'],
  [
    /^No flat was sold in the last (\d+) months — the window was widened to (\d+) months to find any sales at all\.$/,
    'widened',
    'months',
    'wider',
  ],
  [/^The window was widened to (\d+) months to find enough sales\.$/, 'widened', 'wider'],
  [/^No sales of flats are registered in (.+)\.$/, 'none', 'place'],
  [/^No registered sale could be found for (.+)\.$/, 'none', 'place'],
  [/^The register does not know (.+)\.$/, 'none', 'place'],
  [/^(.+) has no district called (.+)\.$/, 'noDistrict', 'place', 'district'],
  [/^The address does not name a city\.$/, 'noCity'],
  [
    /^Only (\d+) sale\(s\) could be found for this flat — the estimate is indicative, not a valuation\.$/,
    'thin',
    'count',
  ],
  [
    /^Only (\d+) registered sale\(s\) could be found for this place [—-] too few to .+$/,
    'tooFew',
    'count',
  ],
  [
    /^No flat was sold on .+ in this window — the comparison fell back to the whole city\.$/,
    'noStreetSales',
  ],
  [
    /^Only (\d+) sale\(s\) on .+ — the comparison fell back to the whole city\.$/,
    'fewStreetSales',
    'count',
  ],
  [/^Flats of a similar size \((.+)\)\.$/, 'similarSize', 'band'],
  [
    /^Not enough flats of a similar size were sold on the comparison area — the comparison widened to every size\.$/,
    'everySize',
  ],
  [/^Flats with (\d+) rooms\.$/, 'rooms', 'rooms'],
  [
    /^The register publishes the sales of this place without naming a street - the comparison is the city and not a street\.$/,
    'noStreets',
  ],
  [
    /^The figure is measured on the most recent of them - the page reads a bounded number of the register's sales\.$/,
    'mostRecent',
  ],
  [
    /^Several towns are called (.+)\. This is the one with the most sales: (.+)\.$/,
    'severalTowns',
    'city',
    'place',
  ],
  [
    /^Read from this listing's own asking price per square metre - no comparable sale was read\.$/,
    'ownPrice',
  ],
];

/** The key of a sentence and what stands in it; `null` for one the page does not repeat. */
export function readNote(
  note: string
): { key: string; values: Record<string, string | number> } | null | undefined {
  for (const [shape, key, ...names] of NOTES) {
    const found = shape.exec(note);
    if (!found) continue;
    if (key === null) return null;
    const values = names.map((name, gap) => {
      const value = found[gap + 1];
      return [name, /^\d+$/.test(value) ? Number(value) : value];
    });
    return { key, values: Object.fromEntries(values) };
  }
  return undefined;
}

export function ValuationNotes({ notes }: { notes: string[] }) {
  const t = useTranslations('pages.valuation.notes');

  const said = notes.flatMap((note) => {
    const read = readNote(note);
    if (read === null) return [];
    if (read === undefined) return [note];
    const county = COUNTY.exec(String(read.values.place ?? ''));
    return [
      t(
        read.key,
        county
          ? { ...read.values, place: t('county', { county: county[1], voivodeship: county[2] }) }
          : read.values
      ),
    ];
  });

  if (!said.length) return null;
  return (
    <ul className="flex flex-col gap-1">
      {[...new Set(said)].map((note) => (
        <li key={note} className="text-annot leading-5 text-muted-foreground">
          {note}
        </li>
      ))}
    </ul>
  );
}
