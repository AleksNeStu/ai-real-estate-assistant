/**
 * Every page takes its column from the page frame (DESIGN.md §5).
 *
 * The measures were already tokens, and still the pages drifted: one column
 * had a 16px gutter on a phone and the next 24px, the title of one page
 * started 24px under the top bar and the next 40px, and a short page let the
 * footer float half-way up the window. Each page wrote its own `max-w-*` and
 * its own padding, and every copy was a chance to differ.
 *
 * So the measure utilities are written in one place - `page-shell.tsx` -
 * and in the few pieces of chrome that are not a page column (the top bar,
 * the footers, the banners, the landing sections and the chat's reading
 * column). A page that needs a column calls `pageShellClass()` or renders
 * `PageShell`.
 */

import fs from 'fs';
import path from 'path';
import { describe, it, expect } from '@jest/globals';

const SRC_DIR = path.join(__dirname, '..', '..', '..');

/** The files that may write a measure utility themselves, and why. */
const ALLOWED = new Set(
  [
    'components/ui/page-shell.tsx', // the frame itself
    'components/landing/section.tsx', // the landing's section frame
    'components/landing/hero.tsx', // the first view, framed like a section
    'components/landing/footer.tsx', // chrome
    'components/layout/site-footer.tsx', // chrome
    'components/shell/top-bar.tsx', // chrome: the gutter every column matches
    'components/pwa/offline-banner.tsx', // chrome
    'components/pwa/update-banner.tsx', // chrome
    'app/[locale]/chat/page.tsx', // the reading column of a full-height chat
  ].map((file) => path.normalize(file))
);

const MEASURE = /\bmax-w-(?:page|app|read)\b/;

function sourceFiles(dir: string, found: string[] = []): string[] {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === '__tests__') continue;
      sourceFiles(full, found);
    } else if (/\.tsx$/.test(entry.name) && !/\.(test|spec)\.tsx$/.test(entry.name)) {
      found.push(full);
    }
  }
  return found;
}

describe('the page frame', () => {
  it('is the only place a page column takes its measure', () => {
    const offenders = sourceFiles(SRC_DIR)
      .map((file) => path.relative(SRC_DIR, file))
      .filter((file) => !ALLOWED.has(path.normalize(file)))
      .filter((file) => MEASURE.test(fs.readFileSync(path.join(SRC_DIR, file), 'utf8')));

    expect(offenders).toEqual([]);
  });

  it('keeps one gutter: no page column narrows it on a phone', () => {
    const offenders = sourceFiles(SRC_DIR)
      .map((file) => path.relative(SRC_DIR, file))
      .filter((file) => /px-4 (?:sm|md):px-6/.test(fs.readFileSync(path.join(SRC_DIR, file), 'utf8')));

    expect(offenders).toEqual([]);
  });
});
