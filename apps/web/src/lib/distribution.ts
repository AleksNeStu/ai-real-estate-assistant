import { extensions } from '../extensions';

/** The name of the site in link previews and in the data for search engines. */
export const SITE_NAME = extensions.site?.name ?? 'PropVector AI Demo';

function isUnder(path: string, route: string): boolean {
  return path === route || path.startsWith(`${route}/`);
}

/** Whether this distribution has a page of the application. The path has no locale. */
export function hasPage(path: string): boolean {
  const normalized = path.replace(/\/{2,}/g, '/').replace(/(.)\/+$/, '$1');
  return !(extensions.without ?? []).some((route) => isUnder(normalized, route));
}

/** Whether a search engine should list a page this distribution has. The path has no locale. */
export function isListed(path: string): boolean {
  const normalized = path.replace(/\/{2,}/g, '/').replace(/(.)\/+$/, '$1');
  return !(extensions.unlisted ?? []).some((route) => isUnder(normalized, route));
}

/** The page a distribution shows at this address instead of the application's, if it has one. */
export function ownPageAt(path: string): string | undefined {
  const pages = extensions.pages ?? {};
  const normalized = path.replace(/\/{2,}/g, '/').replace(/(.)\/+$/, '$1');
  return Object.hasOwn(pages, normalized) ? pages[normalized] : undefined;
}
