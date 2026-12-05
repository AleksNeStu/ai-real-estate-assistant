'use client';

import { Search as SearchIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ParsedChips } from '@/components/search/parsed-chips';

import type { SearchModel } from './use-search-query';

/** The query bar: the sentence, and the filters the server applied. */
export function QueryBar({ model }: { model: SearchModel }) {
  const {
    chips,
    filtersOpen,
    handleSearch,
    loading,
    query,
    setFiltersOpen,
    setQuery,
    t,
    tCommon,
    total,
  } = model;
  return (
    <form
      onSubmit={handleSearch}
      role="search"
      aria-label={t('searchLabel')}
      className="flex shrink-0 flex-col gap-2.5 border-b border-border px-6 py-3"
    >
      <div className="flex gap-2">
        <div className="relative min-w-0 flex-1">
          <SearchIcon
            className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <input
            type="text"
            data-testid="search-input"
            placeholder={t('placeholder')}
            className={[
              'h-11 w-full rounded-lg border border-input bg-background',
              'pl-9 pr-4 text-body',
              'placeholder:text-muted-foreground focus-visible:outline-none',
              'focus-visible:outline-2 focus-visible:outline-ring/50',
              'disabled:cursor-not-allowed disabled:opacity-50',
            ].join(' ')}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label={t('queryLabel')}
            required
            disabled={loading}
          />
        </div>
        <Button
          type="submit"
          data-testid="search-submit"
          disabled={loading || !query.trim()}
          aria-busy={loading ? 'true' : 'false'}
          aria-label={loading ? tCommon('searching') : tCommon('search')}
          className="h-11 rounded-lg px-5"
        >
          {loading ? tCommon('searching') : tCommon('search')}
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <ParsedChips
          chips={chips}
          note={chips.length ? t('parsed.note') : undefined}
          count={total}
        />
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => setFiltersOpen((open) => !open)}
          aria-expanded={filtersOpen}
          data-testid="search-filters-toggle"
          className="h-7 rounded-full px-3 text-annot lg:hidden"
        >
          {t('filters.title')}
        </Button>
      </div>
    </form>
  );
}
