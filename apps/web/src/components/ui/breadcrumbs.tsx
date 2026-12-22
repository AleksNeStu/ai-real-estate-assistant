import Link from 'next/link';

import type { Crumb } from '@/lib/structured-data';

/**
 * Where the page sits in the site.
 *
 * The same list feeds the page's BreadcrumbList, so what a search result
 * shows and what the page shows are one path. The last step is the page
 * itself: it is text and not a link.
 */
export function Breadcrumbs({ crumbs, label }: { crumbs: Crumb[]; label: string }) {
  return (
    <nav aria-label={label} data-testid="breadcrumbs">
      <ol className="m-0 flex list-none flex-wrap items-center gap-x-2 gap-y-1 p-0 text-annot text-muted-foreground">
        {crumbs.map((crumb, index) => {
          const last = index === crumbs.length - 1;
          return (
            <li key={crumb.url} className="flex min-w-0 items-center gap-2">
              {index > 0 ? (
                <span aria-hidden="true" className="font-mono">
                  /
                </span>
              ) : null}
              {last ? (
                <span aria-current="page" className="truncate text-foreground">
                  {crumb.name}
                </span>
              ) : (
                <Link
                  href={crumb.url.replace(/^https?:\/\/[^/]+/, '')}
                  className="inline-flex min-h-6 items-center underline-offset-4 hover:text-foreground hover:underline"
                >
                  {crumb.name}
                </Link>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
