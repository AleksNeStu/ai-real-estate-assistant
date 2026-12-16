/**
 * The files the site serves as they are carry no internal working notes.
 *
 * Everything under `public/` and the app icon reaches the visitor byte for
 * byte - no build step strips a comment from them. A comment that named the
 * internal design notes was served with every favicon request, so the guard
 * reads every such file and fails on any mention of those notes.
 */

import fs from 'fs';
import path from 'path';
import { describe, it, expect } from '@jest/globals';

const WEB_ROOT = path.join(__dirname, '..', '..', '..');

const TEXT_EXTENSIONS = new Set(['.svg', '.txt', '.json', '.xml', '.js', '.webmanifest', '.html']);

/** Words that only the internal notes use. */
const PRIVATE_TOKENS = /DESIGN\.md|PRODUCT\.md|impeccable|design-system|design-handoff/i;

function servedTextFiles(dir: string): string[] {
  const files: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) files.push(...servedTextFiles(full));
    else if (TEXT_EXTENSIONS.has(path.extname(entry.name).toLowerCase())) files.push(full);
  }
  return files;
}

describe('the served static files', () => {
  const files = [
    ...servedTextFiles(path.join(WEB_ROOT, 'public')),
    path.join(WEB_ROOT, 'src', 'app', 'icon.svg'),
  ];

  it('finds the files it guards', () => {
    expect(files.length).toBeGreaterThan(3);
  });

  for (const file of files) {
    it(`${path.relative(WEB_ROOT, file)} names no internal note`, () => {
      expect(fs.readFileSync(file, 'utf-8')).not.toMatch(PRIVATE_TOKENS);
    });
  }
});
