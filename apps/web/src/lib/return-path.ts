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
