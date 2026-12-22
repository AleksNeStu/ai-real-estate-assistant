import { extensions } from '@/extensions';

import type { NavLink } from './extensions';

/** The links of the application's bar. */
export const MAIN_LINKS: NavLink[] = [
  { href: '/search', label: 'shell.nav.search' },
  { href: '/chat', label: 'shell.nav.assistant' },
  { href: '/city-overview', label: 'shell.nav.cities' },
  { href: '/analytics', label: 'shell.nav.analytics' },
  { href: '/tools', label: 'shell.nav.tools' },
  { href: '/agents', label: 'shell.nav.agents' },
  { href: '/knowledge', label: 'shell.nav.knowledge' },
  ...extensions.nav.main,
];

/** The links behind "More". */
export const MORE_LINKS: NavLink[] = [
  { href: '/market-trends', label: 'shell.nav.marketTrends' },
  { href: '/cma', label: 'shell.nav.cma' },
  { href: '/valuation', label: 'shell.nav.valuation' },
  { href: '/showcase', label: 'shell.nav.showcase' },
  { href: '/metrics', label: 'shell.nav.metrics' },
  ...extensions.nav.more,
];
