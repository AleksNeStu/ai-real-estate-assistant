'use client';

import { Suspense } from 'react';
import { useTranslations } from 'next-intl';

import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';

import { MapPane } from './map-pane';
import { QueryBar } from './query-bar';
import { ResultsPane } from './results-pane';
import { SearchFiltersAside } from './search-filters-aside';
import { useSearchQuery } from './use-search-query';

/**
 * The search route: the query bar over three panes - the filters, the
 * results and the map. The behaviour lives in `useSearchQuery` and its two
 * hooks; the panes only draw it.
 */
function SearchPageContent() {
  const model = useSearchQuery();
  const tPage = useTranslations('pages.search');

  return (
    <div className={cn(pageShellClass('page'), 'bg-background')} aria-live="polite">
      {/* The route has a name for the search engine and the screen reader;
          the top bar of the application already carries it on the screen. */}
      <h1 className="sr-only">{tPage('title')}</h1>

      <QueryBar model={model} />

      {/* The three panes: the filters, the results, the map. The route is a
          page of the frame like every other one - all three panes sit inside
          the page measure, and the map ends where the measure ends. */}
      <div
        className={[
          'grid flex-1 grid-cols-1',
          model.showMap
            ? 'lg:grid-cols-[248px_460px_minmax(0,1fr)]'
            : 'lg:grid-cols-[248px_minmax(0,1fr)]',
        ].join(' ')}
      >
        <SearchFiltersAside model={model} />
        <ResultsPane model={model} />
        {model.showMap ? <MapPane model={model} /> : null}
      </div>
    </div>
  );
}

function SearchPageFallback() {
  return (
    <div className={cn(pageShellClass('page'), 'bg-background')}>
      <div className="flex flex-col gap-2.5 border-b border-border px-6 py-3">
        <div className="h-11 w-full bg-muted animate-pulse rounded-lg" />
        <div className="h-4 w-64 bg-muted animate-pulse rounded" />
      </div>
      <div className="grid flex-1 grid-cols-1 lg:grid-cols-[248px_460px_minmax(0,1fr)]">
        <div className="hidden h-150 bg-muted animate-pulse lg:block" />
        <div className="h-100 bg-muted animate-pulse" />
        <div className="hidden h-105 bg-muted animate-pulse lg:block" />
      </div>
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<SearchPageFallback />}>
      <SearchPageContent />
    </Suspense>
  );
}
