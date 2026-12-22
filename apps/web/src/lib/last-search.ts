/**
 * The search a visitor is in the middle of.
 *
 * The question lives in the address of the search page, so a reload and the
 * browser's own Back keep it. A listing opened from the map or the list is
 * another address; its "back to search" link reads the last one from here.
 * The value is per tab and it is only ever a path of this site.
 */
const KEY = 'aire:last-search';

/** Writes the question into the address bar, without a navigation. */
export function rememberSearch(params: Record<string, string | undefined>): void {
  if (typeof window === 'undefined') return;
  const url = new URL(window.location.href);
  for (const [name, value] of Object.entries(params)) {
    if (value) url.searchParams.set(name, value);
    else url.searchParams.delete(name);
  }
  window.history.replaceState(window.history.state, '', url);
  try {
    window.sessionStorage.setItem(KEY, url.pathname + url.search);
  } catch {
    // A browser that keeps no storage still has the address bar.
  }
}

/** The address of the last search, or the empty search page. */
export function lastSearchHref(locale: string): string {
  const fallback = `/${locale}/search`;
  if (typeof window === 'undefined') return fallback;
  try {
    const stored = window.sessionStorage.getItem(KEY);
    return stored && stored.startsWith(fallback) ? stored : fallback;
  } catch {
    return fallback;
  }
}
