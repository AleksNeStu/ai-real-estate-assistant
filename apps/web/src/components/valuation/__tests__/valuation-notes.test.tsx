import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { render, screen } from '@testing-library/react';

import en from '../../../../messages/en.json';
import pl from '../../../../messages/pl.json';
import ru from '../../../../messages/ru.json';
import { readNote, ValuationNotes } from '../valuation-notes';

const API = join(__dirname, '../../../../../api');
const SOURCES = [
  'services/rcn_valuation.py',
  'agents/services/valuation.py',
  'api/routers/tools/analysis.py',
];

/** Every sentence the server writes under a price, with something in each gap. */
function sentences(): string[] {
  const opened =
    /(?:notes\.append\(|notes=\[|\[\], (?:notes \+ )?\[|market_note = \(?|towns\[0\]\.counties,)\s*((?:f?"[^"]*"\s*)+)/g;
  return SOURCES.flatMap((file) =>
    [...readFileSync(join(API, file), 'utf8').matchAll(opened)]
      .map(([, literals]) =>
        [...literals.matchAll(/"([^"]*)"/g)]
          .map(([, text]) => text)
          .join('')
          .replace(/\{[^}]*\}/g, '12')
      )
      .filter(Boolean)
  );
}

describe('the notes under a price', () => {
  it('knows every sentence the server can write', () => {
    const all = sentences();
    expect(all.length).toBeGreaterThanOrEqual(22);
    expect(all.filter((note) => readNote(note) === undefined)).toEqual([]);
  });

  it.each([
    ['en', en],
    ['pl', pl],
    ['ru', ru],
  ])('has words for each of them in %s', (_, messages) => {
    const words: Record<string, string> = messages.pages.valuation.notes;
    const keys = sentences().flatMap((note) => readNote(note)?.key ?? []);
    expect(keys.filter((key) => !words[key])).toEqual([]);
    expect(words.county).toBeTruthy();
  });

  it('says them in the words of the page, and what the page shows already once', () => {
    render(
      <ValuationNotes
        notes={[
          'Secondary market only (rynekWtorny).',
          'Only 3 sale(s) on Długa — the comparison fell back to the whole city.',
          'Several towns are called Brzesko. This is the one with the most sales: county brzeski, voivodeship małopolskie.',
          'Based on 22 registered sale(s) between 2025-09-10 and 2026-11-05.',
          'A sentence of an extension.',
        ]}
      />
    );
    expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Secondary market only.',
      'Only 3 sales on this street, so the comparison is the whole city.',
      'Several towns are called Brzesko. This is the one with the most sales: brzeski county, małopolskie.',
      'A sentence of an extension.',
    ]);
  });
});

it('translates the note about the name the register has for a street', () => {
  expect(
    readNote('The register calls this street JÓZEFA DIETLA: its sales are the ones counted.')
  ).toEqual({ key: 'registerStreet', values: { street: 'JÓZEFA DIETLA' } });
});
