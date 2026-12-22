import type { Metadata } from 'next';
import type { ReactNode } from 'react';

import { routeMetadata } from '@/lib/metadata';

/**
 * The metadata of /<locale>/search.
 *
 * The page itself is a client component, so it cannot export metadata - this
 * server layout is where the route declares what it is. Without it every
 * public route inherited the layout's title and description, and fourteen
 * routes claimed to be the same page.
 */
export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  return routeMetadata(locale, '/search', 'search', 'pages');
}

/**
 * The search reads its question from the address, so it is rendered per
 * request. Prerendered, everything that reads the address waits for the
 * browser, and the page arrives as an empty frame.
 */
export const dynamic = 'force-dynamic';

export default function SearchLayout({ children }: { children: ReactNode }) {
  return children;
}
