/**
 * A tab that is older than the last release asks for code that is no longer
 * there. Next.js reloads by itself when it notices on a navigation
 * (`deploymentId` in next.config.ts); a part of the page that loads later
 * fails with an error instead. Then the page is loaded again, once: a second
 * failure within five minutes is a real one and gets the error page.
 */
const KEY = 'reloaded-for-new-build';
const ONCE_IN_MS = 5 * 60 * 1000;

export const isMissingBuildFile = (error: unknown): boolean => {
  const { name = '', message = '' } = (error ?? {}) as Partial<Error>;
  return (
    name === 'ChunkLoadError' ||
    /loading (css )?chunk [\w-]+ failed|failed to (load chunk|fetch dynamically imported module)/i.test(
      message
    )
  );
};

/** True when the page is being loaded again, so there is nothing to show. */
export function reloadForNewBuild(
  error: unknown,
  page: Pick<Window, 'sessionStorage' | 'location'> = window
): boolean {
  if (!isMissingBuildFile(error)) return false;
  try {
    if (Date.now() - Number(page.sessionStorage.getItem(KEY) ?? 0) < ONCE_IN_MS) return false;
    page.sessionStorage.setItem(KEY, String(Date.now()));
  } catch {
    // Without a memory it could go round and round.
    return false;
  }
  page.location.reload();
  return true;
}
