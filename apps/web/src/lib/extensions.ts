import type { ComponentType } from 'react';

import type { Locale } from '@/i18n/config';
import type { Messages } from '@/i18n/merge';
import type { PlaceFigures } from '@/lib/api/places';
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

/** Whose site it is. Without one it is the demo of this repository, and says so. */
export interface Site {
  /** The name in link previews and in the data for search engines. */
  name: string;
  /** Who publishes it. What is given beside the name goes into the data for search engines. */
  publisher: {
    name: string;
    url: string;
    /** A picture in `public`, such as `/pro/logo.png`. */
    logo?: string;
    email?: string;
    address?: { street: string; postalCode: string; city: string; country: string };
  };
  title: (locale: string) => string;
  description: (locale: string) => string;
  keywords: string[];
  /** The picture of a link to the site: a PNG of 1200x630 in `public`, such as `/pro/link.png`. */
  image?: string;
  /** The hand-written half of `/llms.txt`. The routes and the languages are added to it. */
  llms: string;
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
  /** Other origins the browser may send requests to. The content security policy names them. */
  connect?: string[];
  /** Words for a locale, in namespaces of their own. */
  messages: (locale: string) => Promise<Messages>;
  /** Words of the application this distribution says differently. A key it does not have is ignored. */
  wording?: (locale: string) => Promise<Messages>;
  /** The languages of the site, when it is not all of them. English is always one. */
  locales?: readonly Locale[];
  /**
   * The language a visitor is sent to when the address names none, instead of English. The
   * browser is not asked then; a language the visitor chose is kept.
   */
  defaultLocale?: Locale;
  site?: Site;
  /**
   * Pages of its own at an address of the application: `{ '/terms': '/our-terms' }` answers
   * `/en/terms` with the page `/our-terms`. The visitor sees the first address, so the page
   * names that one as its canonical.
   */
  pages?: Record<string, string>;
  /** Pages of the application this distribution does not have. They answer 404 and nothing links to them. */
  without?: readonly string[];
  /**
   * Pages people use and a search engine should not list, such as `['/tools']`, with the pages
   * under them. They open as before.
   */
  unlisted?: readonly string[];
}

/** The places on the application's own pages where a distribution may put a block. */
export interface Slots {
  /** The footer of every page, instead of the application's own two. */
  footer?: ComponentType;
  /** Under the photos of a listing that is saved. */
  listing?: ComponentType<{ listing: AgentProperty }>;
  /** On the card of a client, after the notes. */
  client?: ComponentType<{ client: Client; looksOn: boolean }>;
  /** Under a valuation, for its agent. The page a seller opens from a link does not show it. */
  valuation?: ComponentType<{ valuation: DeedValuation; looksOn: boolean }>;
  /** On the public page of a town, a district or a county, under its figures. */
  place?: ComponentType<{ place: PlaceFigures; locale: string }>;
}
