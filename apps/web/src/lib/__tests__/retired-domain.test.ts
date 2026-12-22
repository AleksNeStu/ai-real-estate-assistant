import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

/**
 * The demo's earlier address is retired and belongs to other products.
 *
 * A link, a canonical or a monitor that still names it sends a reader (and a
 * crawler) to somebody else's site. The dated records say `former-demo.invalid`
 * instead: what was measured stays, the name does not.
 */
const REPO_ROOT = join(process.cwd(), '..', '..');
const RETIRED = ['kit', 'tray'].join('');

describe('the retired demo address', () => {
  it('is named by no tracked file', () => {
    let hits = '';
    try {
      hits = execFileSync('git', ['grep', '-l', '-i', '-F', RETIRED], {
        cwd: REPO_ROOT,
        encoding: 'utf-8',
      });
    } catch (error) {
      // `git grep` exits 1 when nothing matches - the outcome this test wants.
      if ((error as { status?: number }).status !== 1) throw error;
    }
    expect(hits.trim()).toBe('');
  });
});
