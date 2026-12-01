/**
 * The classes the product paints are classes the design system has.
 *
 * The design system has one colour vocabulary: the tokens of `globals.css`
 * and their alpha forms - `chart-3`, `chart-3/10`, `chart-3-ink`. The
 * Tailwind palette shades - `chart-200`, `success-500` - are not tokens
 * here, and Tailwind emits nothing at all for a class that names one: the
 * border it asked for was never drawn, and nothing said so.
 *
 * One card asked for one. The compact factor card composed its border from
 * the class of its own text - `border-${config.color.split('-')[1]}-200` -
 * which asked for the shade 200 of a colour named "chart": a shade of the
 * Tailwind palette, not of this system. The border it wanted was never
 * painted, and the class said otherwise. The card is a series chip, and its
 * colour is the surface it wears and the ink its text stands in - the
 * border is chrome, the same hairline every other card carries.
 *
 * So the vocabulary is pinned here: no component may name a palette shade,
 * neither written out nor composed from a runtime value. The composed form
 * is the one the defect took, and it is the form a reader of the code
 * cannot see at a glance.
 */

import fs from 'fs';
import path from 'path';
import { describe, it, expect } from '@jest/globals';

const SRC_DIR = path.join(__dirname, '..', '..');

/**
 * A colour utility that names a palette shade.
 *
 * The utility is one of the colour positions (text, background, border,
 * ring, fill, stroke, the gradients, the outline, the decoration, the
 * divide, the shadow), then the name of the colour - either written out
 * or composed from a runtime value - and then a shade in the hundreds.
 *
 * The shades of the Tailwind palette are the trap: the design system has
 * no `-200` of anything, so the class is silently dropped and the element
 * keeps the border of the base layer. A two-digit shade is what a palette
 * shade looks like - the slot of a series is a single digit, and the ink
 * of a series ends in a word.
 */
const PALETTE_SHADE =
  /(?:text|bg|border|ring|fill|stroke|from|to|via|outline|decoration|divide|shadow|accent|caret)-(?:[a-z0-9-]*\$\{[^}]*\}|[a-z0-9-]*)-[0-9]{2,3}\b/g;

/**
 * Every component of the tree, as a list of files.
 *
 * The test directories are left out: they hold the assertions, not the
 * product, and a fixture that names the defect on purpose is not a defect.
 */
function componentFiles(dir: string, found: string[] = []): string[] {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === '__tests__') continue;
      componentFiles(full, found);
    } else if (/\.tsx$/.test(entry.name) && !/\.(test|spec)\.tsx$/.test(entry.name)) {
      found.push(full);
    }
  }
  return found;
}

/**
 * A line that only documents.
 *
 * A comment may name the defect it replaced - that is what a comment is
 * for - but it paints nothing, so the scan looks at the code.
 */
function isComment(line: string): boolean {
  const trimmed = line.trim();
  return trimmed.startsWith('//') || trimmed.startsWith('/*') || trimmed.startsWith('*');
}

describe('the vocabulary of the classes', () => {
  it('names no palette shade of a colour', () => {
    const offenders: string[] = [];
    for (const file of componentFiles(SRC_DIR)) {
      const source = fs.readFileSync(file, 'utf-8');
      source.split('\n').forEach((line, index) => {
        if (isComment(line)) return;
        if (line.match(PALETTE_SHADE)) {
          offenders.push(`${path.relative(SRC_DIR, file)}:${index + 1}  ${line.trim()}`);
        }
      });
    }
    expect(offenders).toEqual([]);
  });

  it('finds a palette shade, and leaves the tokens of the system alone', () => {
    // The scan has to be alive: a pattern that matches nothing would pass
    // every component forever. So it is proved on a source that holds the
    // defect in both forms, a comment that documents it, and four correct
    // uses of the same words.
    const source = [
      '        <div className="border-chart-200" />',
      "        <div className={`border-${config.color.split('-')[1]}-200`} />",
      '        // the card used to compose `border-${config.color.split(\'-\')[1]}-200`',
      '        <div className="bg-chart-1/10" />',
      '        <span className="text-chart-3-ink">the ink</span>',
      '        <div className="rounded-lg border p-3 bg-chart-1/10" />',
      '        <span className="text-app">the size</span>',
    ].join('\n');
    const hits = source
      .split('\n')
      .map((line, index) => ({ line, index }))
      .filter((entry) => !isComment(entry.line) && entry.line.match(PALETTE_SHADE))
      .map((entry) => entry.index);
    expect(hits).toEqual([0, 1]);
  });
});
