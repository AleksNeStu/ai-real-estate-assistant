import { extensions } from '@/extensions';
import { hasPage } from '@/lib/distribution';

import type { NavLink } from './extensions';

/** The application's own links, without the pages a distribution does not have. */
const own = (links: NavLink[]) => links.filter(({ href }) => hasPage(href));

/** The links of the application's bar. */
export const MAIN_LINKS: NavLink[] = [
  ...own([
    { href: '/search', label: 'shell.nav.search' },
    { href: '/chat', label: 'shell.nav.assistant' },
    { href: '/city-overview', label: 'shell.nav.cities' },
    { href: '/analytics', label: 'shell.nav.analytics' },
    { href: '/tools', label: 'shell.nav.tools' },
    { href: '/agents', label: 'shell.nav.agents' },
    { href: '/knowledge', label: 'shell.nav.knowledge' },
  ]),
  ...extensions.nav.main,
];

/** The links behind "More". */
export const MORE_LINKS: NavLink[] = [
  ...own([
    { href: '/market-trends', label: 'shell.nav.marketTrends' },
    { href: '/cma', label: 'shell.nav.cma' },
    { href: '/valuation', label: 'shell.nav.valuation' },
    { href: '/showcase', label: 'shell.nav.showcase' },
    { href: '/metrics', label: 'shell.nav.metrics' },
  ]),
  ...extensions.nav.more,
];

/** What an agent works with, in the menu of the account. */
export const WORKSPACE_LINKS: NavLink[] = [
  ...own([
    { href: '/workspace/today', label: 'shell.account.today' },
    { href: '/workspace/clients', label: 'shell.account.clients' },
    { href: '/workspace', label: 'workspace.listings.title' },
    { href: '/workspace/valuations', label: 'shell.account.valuations' },
    { href: '/leads', label: 'shell.account.leads' },
    { href: '/documents', label: 'shell.account.documents' },
    { href: '/agent-analytics', label: 'shell.account.agentAnalytics' },
    { href: '/workspace/agency', label: 'shell.account.agency' },
  ]),
  ...(extensions.nav.workspace ?? []),
];

/** The same place in the menu for somebody who is no agent, or not yet. */
export const VISITOR_LINKS: NavLink[] = own([
  { href: '/workspace', label: 'auth.workspace' },
  { href: '/documents', label: 'shell.account.documents' },
]);

/** What every account has. */
export const ACCOUNT_LINKS: NavLink[] = own([
  { href: '/favorites', label: 'shell.account.favorites' },
  { href: '/saved-searches', label: 'shell.account.savedSearches' },
  { href: '/settings', label: 'shell.account.settings' },
]);
