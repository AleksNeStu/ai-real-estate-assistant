'use client';

import { Suspense } from 'react';
import { useTranslations } from 'next-intl';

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
    <div className="flex min-h-full flex-col bg-background" aria-live="polite">
      {/* The route has a name for the search engine and the screen reader;
          the top bar of the application already carries it on the screen. */}
      <h1 className="sr-only">{tPage('title')}</h1>

      <QueryBar model={model} />

      {/* The three panes: the filters, the results, the map. The panes start
          where the page measure starts, under the logo; only the map runs on
          to the right edge of the window (DESIGN.md §5, full-bleed). */}
      <div
        className={[
          'grid flex-1 grid-cols-1 pl-edge',
          model.showMap
            ? 'lg:grid-cols-[248px_460px_minmax(0,1fr)]'
            : 'pr-edge lg:grid-cols-[248px_minmax(0,1fr)]',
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
    <div className="flex min-h-full flex-col bg-background">
      <div className="flex flex-col gap-2.5 border-b border-border px-bleed py-3">
        <div className="h-11 w-full bg-muted animate-pulse rounded-lg" />
        <div className="h-4 w-64 bg-muted animate-pulse rounded" />
      </div>
      <div className="grid flex-1 grid-cols-1 pl-edge lg:grid-cols-[248px_460px_minmax(0,1fr)]">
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
