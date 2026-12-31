import { reloadForNewBuild } from '../stale-build';

const page = (type: string) =>
  ({
    performance: { getEntriesByType: () => [{ type }] },
    location: { reload: jest.fn() },
  }) as unknown as Pick<Window, 'performance' | 'location'>;
const missing = Object.assign(new Error('Loading chunk 12 failed.'), { name: 'ChunkLoadError' });

it('loads the page again once for a file of an older build, then lets the error page speak', () => {
  const tab = page('navigate');
  expect(reloadForNewBuild(missing, tab)).toBe(true);
  expect(tab.location.reload).toHaveBeenCalledTimes(1);
  expect(reloadForNewBuild(missing, page('reload'))).toBe(false);
});

it('leaves every other error alone', () => {
  const tab = page('navigate');
  expect(reloadForNewBuild(new Error('x is undefined'), tab)).toBe(false);
  expect(tab.location.reload).not.toHaveBeenCalled();
});

it('does not fail where the browser cannot say how the page was opened', () => {
  expect(reloadForNewBuild(missing, { performance: {}, location: {} } as never)).toBe(false);
});
