'use client';

import { Search as SearchIcon, MapPin } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/states';
import { PresetSelector } from '@/components/search/preset-selector';
import { ResultsLedger } from '@/components/search/results-ledger';
import type { FilterPreset } from '@/lib/types';
import { RESULTS_MAX } from './search-constants';
import type { SearchModel } from './use-search-query';

/** The results: the ledger, its states and the next page. */
export function ResultsPane({ model }: { model: SearchModel }) {
  const {
    catalogueCities,
    city,
    error,
    exampleQueries,
    handleExampleQuery,
    handleSearch,
    hasSearched,
    limit,
    loadMore,
    loading,
    maxPrice,
    minPrice,
    propertyType,
    query,
    requestId,
    results,
    rooms,
    setMaxPrice,
    setMinPrice,
    setPropertyType,
    setRooms,
    setViewMode,
    shownCount,
    sortLabel,
    t,
    tCommon,
    unmatchedLocation,
    viewMode,
  } = model;
  return (
    <section
      data-testid="search-results"
      className="order-2 flex flex-col lg:border-r lg:border-border"
    >
      <div className="flex flex-col gap-2 border-b border-border px-6 py-2.5">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <p className="min-w-0 text-app">
            {city ? <span className="font-semibold text-foreground">{city}</span> : null}
            <span className="text-muted-foreground">
              {city ? ' · ' : ''}
              {t('results.summarySort', { sort: sortLabel })}
            </span>
          </p>
          <div className="flex items-center gap-3">
            <MonoAnnotation>
              {t('map.shown', { shown: shownCount, total: results.length })}
            </MonoAnnotation>
            <div
              className="inline-flex rounded-md border border-border p-0.5"
              role="group"
              aria-label={t('view.label')}
            >
              {(['list', 'map'] as const).map((mode) => (
                <Button
                  key={mode}
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setViewMode(mode)}
                  className={[
                    'h-auto rounded-sm px-2.5 py-1 text-annot',
                    viewMode === mode
                      ? 'bg-muted font-medium text-foreground'
                      : 'font-normal text-muted-foreground',
                  ].join(' ')}
                  aria-pressed={viewMode === mode}
                  aria-label={t(`view.${mode}`)}
                >
                  {t(`view.${mode}`)}
                </Button>
              ))}
            </div>
          </div>
        </div>

        {hasSearched && results.length > 0 ? (
          <div className="flex flex-wrap items-center gap-2">
            <PresetSelector
              onPresetSelect={(preset: FilterPreset) => {
                // Apply preset filters to state
                const filters = preset.filters;
                if (filters.min_price !== undefined) {
                  setMinPrice(String(filters.min_price));
                }
                if (filters.max_price !== undefined) {
                  setMaxPrice(String(filters.max_price));
                }
                if (filters.min_rooms !== undefined) {
                  setRooms(String(filters.min_rooms));
                }
                if (filters.property_type !== undefined) {
                  setPropertyType(String(filters.property_type));
                }
                // Trigger search with new filters
                setTimeout(() => {
                  const form = document.querySelector(
                    'form[role="search"]'
                  ) as HTMLFormElement | null;
                  if (form) {
                    form.requestSubmit();
                  }
                }, 0);
              }}
              currentFilters={{
                min_price: minPrice.trim() ? Number(minPrice) : undefined,
                max_price: maxPrice.trim() ? Number(maxPrice) : undefined,
                min_rooms: rooms.trim() ? Number(rooms) : undefined,
                property_type: propertyType.trim() || undefined,
              }}
            />
          </div>
        ) : null}
      </div>

      <div className="flex-1">
        {/* STATE 1: Empty state (zero-data) */}
        {!hasSearched && !loading && !error && (
          <EmptyState
            icon={SearchIcon}
            className="px-6"
            title={t('emptyState.title')}
            description={t('emptyState.description')}
            action={
              <div className="flex flex-col items-start gap-2">
                <p className="text-app font-medium text-foreground">
                  {t('emptyState.tryExamples')}
                </p>
                <div className="flex flex-col items-start gap-1">
                  {exampleQueries.map((example, idx) => (
                    <Button
                      key={idx}
                      type="button"
                      variant="link"
                      onClick={() => handleExampleQuery(example)}
                      className="h-auto p-0 text-left text-app font-normal text-foreground"
                      disabled={loading}
                    >
                      &ldquo;{example}&rdquo;
                    </Button>
                  ))}
                </div>
                <p className="text-annot text-muted-foreground">{t('emptyState.exportHint')}</p>
              </div>
            }
          />
        )}

        {/* STATE 2: Loading state. The state belongs to the search that is
                running: `hasSearched` is set before the request starts, so
                the old condition never showed the skeletons. The results of a
                finished search stay on the screen while the next one runs. */}
        {loading && results.length === 0 && (
          <div role="status" aria-live="polite" aria-label={tCommon('loading')}>
            <LoadingState variant="rows" rows={6} className="px-6 py-4" />
          </div>
        )}

        {/* STATE 3: Error state */}
        {error && !loading && (
          <ErrorState
            className="px-6"
            title={t('errors.searchFailed')}
            description={error}
            onRetry={() => handleSearch()}
            retryLabel={tCommon('retry')}
            action={
              requestId ? (
                <p className="font-mono text-annot text-muted-foreground">
                  {t('page.requestId', { id: requestId })}
                </p>
              ) : null
            }
          />
        )}

        {/* STATE 4: Populated state. The ledger knows how to say that it
                is empty, so the whole result set goes to it. */}
        {!loading && hasSearched && !error && unmatchedLocation ? (
          <EmptyState
            icon={MapPin}
            className="px-6"
            title={t('unmatched.title', { place: unmatchedLocation })}
            description={
              catalogueCities.length
                ? t('unmatched.description', { cities: catalogueCities.join(', ') })
                : t('unmatched.descriptionUnknown')
            }
          />
        ) : null}
        {!loading && hasSearched && !error && !unmatchedLocation && (
          <ResultsLedger results={results} query={query} />
        )}

        {/* The next page of the ledger. The ranking is the same one -
                the page asks for more of the list the search already
                ranked, so the rows that were left out arrive here. */}
        {hasSearched && !error && results.length > 0 && results.length >= limit && (
          <div className="flex justify-center border-t border-border px-6 py-4">
            <Button
              type="button"
              variant="outline"
              onClick={loadMore}
              disabled={loading || limit >= RESULTS_MAX}
              data-testid="search-load-more"
              className="rounded-full px-5"
            >
              {t('results.loadMore')}
            </Button>
          </div>
        )}
      </div>
    </section>
  );
}
