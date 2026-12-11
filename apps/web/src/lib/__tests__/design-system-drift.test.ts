/**
 * The published design system carries the tokens the code has.
 *
 * `docs/design-system/index.html` is a committed artifact: it is built from
 * `apps/web/src/app/globals.css` and it is read by whoever picks the design
 * up. Once it is committed it can drift - and it did. A token was added to
 * the stylesheet, the artifact was not rebuilt, and the page went on
 * showing the old vocabulary. The repository's own checker
 * (`scripts/design/check_design_system.js`) said so - and nothing ran it, so
 * nothing said so out loud.
 *
 * This test is that gate. It runs the checker against the committed tree and
 * fails when the artifact and the code disagree.
 *
 * The second case is the one that keeps the first honest: a comparison that
 * cannot fail would pass forever. So the checker is also run against a copy
 * of the tree in which one token was changed, and it has to report it.
 */

import fs from 'fs';
import os from 'os';
import path from 'path';
import { execFileSync } from 'child_process';
import { describe, it, expect } from '@jest/globals';

const REPO_ROOT = path.join(__dirname, '..', '..', '..', '..', '..');

/** What the checker says about a tree, and what it exits with. */
function runChecker(root: string): { code: number; output: string } {
  const checker = path.join(root, 'scripts', 'design', 'check_design_system.js');
  try {
    const output = execFileSync(process.execPath, [checker], {
      cwd: root,
      encoding: 'utf-8',
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    return { code: 0, output };
  } catch (error) {
    const failure = error as { status?: number; stdout?: string; stderr?: string };
    return {
      code: typeof failure.status === 'number' ? failure.status : 1,
      output: `${failure.stdout ?? ''}${failure.stderr ?? ''}`,
    };
  }
}

/**
 * A copy of the parts of the tree the checker reads.
 *
 * The checker resolves its paths from its own location, so a copy of the
 * script inside a copy of the tree reads THAT tree. Nothing of the real
 * checkout is touched.
 */
function copyOfTheCheckedTree(): string {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'design-drift-'));
  for (const relative of [
    'scripts/design',
    'docs/design-system',
    'apps/web/src/app/globals.css',
    'apps/web/src/components/ui',
    'DESIGN.md',
  ]) {
    const from = path.join(REPO_ROOT, relative);
    // A path the checkout does not carry is skipped, the way the checker
    // skips it: DESIGN.md is gitignored, so it is present on a developer
    // machine and absent from a clean CI checkout. Copying it as if it were
    // guaranteed made this test green locally and red in CI.
    if (!fs.existsSync(from)) continue;
    const to = path.join(temp, relative);
    fs.mkdirSync(path.dirname(to), { recursive: true });
    if (fs.statSync(from).isDirectory()) {
      fs.cpSync(from, to, { recursive: true });
    } else {
      fs.copyFileSync(from, to);
    }
  }
  return temp;
}

describe('the published design system', () => {
  it('carries the tokens of the code', () => {
    const { code, output } = runChecker(REPO_ROOT);
    expect(output).toContain('no drift');
    expect(code).toBe(0);
  });

  it('reports a token that the artifact does not carry', () => {
    // The scan has to be alive: a comparison that never fails would pass
    // the tree above forever. So the tree is copied, one token is changed
    // in the copy, and the checker has to name it.
    const temp = copyOfTheCheckedTree();
    try {
      const tokenFile = path.join(temp, 'apps', 'web', 'src', 'app', 'globals.css');
      const css = fs.readFileSync(tokenFile, 'utf-8');
      fs.writeFileSync(
        tokenFile,
        css.replace(':root {', ':root {\n  --drift-probe: 1px;'),
        'utf-8'
      );

      const { code, output } = runChecker(temp);
      expect(code).toBe(1);
      expect(output).toContain('drift-probe');
    } finally {
      fs.rmSync(temp, { recursive: true, force: true });
    }
  });
});
