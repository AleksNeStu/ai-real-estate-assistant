import type { Messages } from '@/i18n/merge';

/** A link of the bar. The label is a full message key, such as `shell.nav.search`. */
export interface NavLink {
  href: string;
  label: string;
}

/**
 * What a distribution of this application adds to it.
 *
 * The pages themselves are files under `src/app`. This is everything around
 * them: the links, who may open them, whether a crawler is told, and the words.
 */
export interface Extensions {
  /** Links after the application's own: in the bar, in its "More" menu, and in an agent's menu. */
  nav: { main: NavLink[]; more: NavLink[]; workspace?: NavLink[] };
  /** Pages anybody may open. A page listed nowhere asks for a sign-in. */
  publicRoutes: string[];
  /** Pages that explain what an account gives and offer to sign in. */
  accountRoutes: string[];
  /** The public pages a search engine should index. */
  sitemap: string[];
  /** Words for a locale, in namespaces of their own. */
  messages: (locale: string) => Promise<Messages>;
}
