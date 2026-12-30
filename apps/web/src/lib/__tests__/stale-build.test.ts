import { reloadForNewBuild } from '../stale-build';

const page = () => {
  const memory = new Map<string, string>();
  return {
    sessionStorage: {
      getItem: (key: string) => memory.get(key) ?? null,
      setItem: (key: string, value: string) => void memory.set(key, value),
    },
    location: { reload: jest.fn() },
  } as unknown as Pick<Window, 'sessionStorage' | 'location'>;
};

const missing = Object.assign(new Error('Loading chunk 12 failed.'), { name: 'ChunkLoadError' });

it('loads the page again once for a file of an older build, then lets the error page speak', () => {
  const tab = page();
  expect(reloadForNewBuild(missing, tab)).toBe(true);
  expect(reloadForNewBuild(missing, tab)).toBe(false);
  expect(tab.location.reload).toHaveBeenCalledTimes(1);
});

it('leaves every other error alone', () => {
  const tab = page();
  expect(reloadForNewBuild(new Error('x is undefined'), tab)).toBe(false);
  expect(tab.location.reload).not.toHaveBeenCalled();
});
