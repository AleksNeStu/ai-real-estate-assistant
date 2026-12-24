import type { ComponentType } from 'react';

import type { Messages } from '@/i18n/merge';
import type { AgentProperty, Client, DeedValuation } from '@/lib/types';

/** A link of the bar. The label is a full message key, such as `shell.nav.search`. */
export interface NavLink {
  href: string;
  label: string;
}

/** A page another site may show in a frame. Its visitors have no account, so it is a public one. */
export interface Framing {
  /** The page without the locale, such as `/widget`. The pages under it are framed too. */
  route: string;
  /** Who may show it: `https://example.com`, `https://*.example.com`, or `*` for anybody. */
  origins: string[];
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
  /** Pages another site may show in a frame. Without this there is none. */
  framing?: Framing[];
  /** Words for a locale, in namespaces of their own. */
  messages: (locale: string) => Promise<Messages>;
}

/** The places on the application's own pages where a distribution may put a block. */
export interface Slots {
  /** Under the photos of a listing that is saved. */
  listing?: ComponentType<{ listing: AgentProperty }>;
  /** On the card of a client, after the notes. */
  client?: ComponentType<{ client: Client; looksOn: boolean }>;
  /** Under a valuation, for its agent. The page a seller opens from a link does not show it. */
  valuation?: ComponentType<{ valuation: DeedValuation; looksOn: boolean }>;
}
