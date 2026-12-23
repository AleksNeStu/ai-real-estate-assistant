/** Any address will do: it only shows whether a path leaves the site. */
const HERE = 'https://here.invalid';

/**
 * The page somebody came for before they were asked to sign in.
 *
 * It arrives in the address, so anybody can write anything there. What does not
 * stay on this site is not a page to go back to: a sign-in that ends on another
 * site is how a password is stolen.
 */
export function returnPath(raw: string | null | undefined): string | null {
  if (!raw?.startsWith('/')) return null;
  try {
    const { origin, pathname, search, hash } = new URL(raw, HERE);
    if (origin !== HERE || pathname.startsWith('//')) return null;
    return `${pathname}${search}${hash}`;
  } catch {
    return null;
  }
}

/** The same page, for a link between the sign-in and the sign-up. */
export function withReturn(href: string, raw: string | null | undefined): string {
  const path = returnPath(raw);
  return path ? `${href}?redirect=${encodeURIComponent(path)}` : href;
}

const KEPT = 'return-path';

/**
 * Keep the page for somebody who signs in elsewhere, at Google say, and comes
 * back without it. The tab holds it, and hands it out once.
 */
export function keepReturnPath(raw: string | null | undefined): void {
  const path = returnPath(raw);
  try {
    if (path) sessionStorage.setItem(KEPT, path);
    else sessionStorage.removeItem(KEPT);
  } catch {
    // A browser that keeps nothing. The sign-in works, and ends on the first page.
  }
}

/** The page that was kept, and never again. */
export function takeReturnPath(): string | null {
  try {
    const path = sessionStorage.getItem(KEPT);
    sessionStorage.removeItem(KEPT);
    return returnPath(path);
  } catch {
    return null;
  }
}
