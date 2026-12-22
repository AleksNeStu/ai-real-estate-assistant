import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

/**
 * The demo's earlier address is retired and belongs to other products.
 *
 * A link, a canonical or a monitor that still names it sends a reader (and a
 * crawler) to somebody else's site. The dated records keep it - the changelog
 * and the metric snapshots say what was measured where - so the guard covers
 * what ships and what is read as current: the code, the deployment, the
 * workflows, the README and the living guides.
 */
const REPO_ROOT = join(process.cwd(), '..', '..');
const RETIRED = ['kit', 'tray.com'].join('');
const LIVING = [
  'apps',
  'deploy',
  '.github',
  'README.md',
  'docs/marketing',
  'docs/community/SEO_INDEXING_SETUP.md',
];

describe('the retired demo address', () => {
  it('is named by nothing that ships and by no living guide', () => {
    let hits = '';
    try {
      hits = execFileSync('git', ['grep', '-l', '-i', '-F', RETIRED, '--', ...LIVING], {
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
