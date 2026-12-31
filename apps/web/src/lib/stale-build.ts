/**
 * A tab that is older than the last deploy asks for code that is no longer there. Next.js reloads by itself when it notices on a
 * navigation (`deploymentId` in next.config.ts); a part of the page loaded later fails with an error instead. Then the page is loaded
 * again, once: a page that already came from a reload gets the error screen. The browser remembers that itself, so nothing is stored.
 */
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
  page: Pick<Window, 'performance' | 'location'> = window
): boolean {
  if (!isMissingBuildFile(error)) return false;
  // An error page must not fail itself: a browser that cannot say how the page was opened shows the error.
  const [visit] = (page.performance.getEntriesByType?.('navigation') ??
    []) as PerformanceNavigationTiming[];
  if (!visit || visit.type === 'reload') return false;
  page.location.reload();
  return true;
}
