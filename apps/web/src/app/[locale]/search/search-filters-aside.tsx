'use client';

import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { SaveSearchButton } from '@/components/search/save-search-button';
import { CONTROL_CLASS, MONO_CONTROL_CLASS, LABEL_CLASS } from './search-constants';
import { ExportPanel } from './export-panel';
import type { SearchModel } from './use-search-query';

/** The filters, the saved search and the export. */
export function SearchFiltersAside({ model }: { model: SearchModel }) {
  const {
    city,
    filtersOpen,
    listingsInCity,
    loading,
    maxPrice,
    minPrice,
    propertyType,
    query,
    resetFilters,
    rooms,
    setMaxPrice,
    setMinPrice,
    setPropertyType,
    setRooms,
    setSortBy,
    setSortOrder,
    sortBy,
    sortOrder,
    t,
  } = model;
  return (
    <aside
      data-testid="search-filters"
      className={[
        'border-b border-border px-6 py-4 lg:border-b-0 lg:border-r',
        filtersOpen ? 'block' : 'hidden',
        'lg:block',
      ].join(' ')}
    >
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-app font-semibold text-foreground">{t('filters.title')}</h2>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={resetFilters}
          disabled={loading}
          className="h-7 px-2 text-annot font-normal text-muted-foreground"
        >
          {t('filters.reset')}
        </Button>
      </div>

      <div className="mt-4 flex flex-col gap-4">
        <div className="flex flex-col gap-1.5">
          <span className={LABEL_CLASS}>{t('filters.city')}</span>
          <div className="flex h-9 items-center justify-between gap-2 rounded-md border border-input bg-background px-2.5">
            <span className="truncate font-mono text-label text-foreground">{city ?? ''}</span>
            {city ? (
              <MonoAnnotation className="shrink-0">
                {t('filters.inResults', { count: listingsInCity })}
              </MonoAnnotation>
            ) : null}
          </div>
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="min-price" className={LABEL_CLASS}>
            {t('filters.minPrice')}
          </label>
          <input
            id="min-price"
            type="number"
            inputMode="numeric"
            min={0}
            className={MONO_CONTROL_CLASS}
            value={minPrice}
            onChange={(e) => setMinPrice(e.target.value)}
            aria-label={t('filters.minPrice')}
            disabled={loading}
          />
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="max-price" className={LABEL_CLASS}>
            {t('filters.maxPrice')}
          </label>
          <input
            id="max-price"
            type="number"
            inputMode="numeric"
            min={0}
            className={MONO_CONTROL_CLASS}
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            aria-label={t('filters.maxPrice')}
            disabled={loading}
          />
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="rooms" className={LABEL_CLASS}>
            {t('filters.minRooms')}
          </label>
          <input
            id="rooms"
            type="number"
            inputMode="numeric"
            min={0}
            className={MONO_CONTROL_CLASS}
            value={rooms}
            onChange={(e) => setRooms(e.target.value)}
            aria-label={t('filters.minRooms')}
            disabled={loading}
          />
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="property-type" className={LABEL_CLASS}>
            {t('filters.propertyType')}
          </label>
          <select
            id="property-type"
            className={CONTROL_CLASS}
            value={propertyType}
            onChange={(e) => setPropertyType(e.target.value)}
            aria-label={t('filters.propertyType')}
            disabled={loading}
          >
            <option value="">{t('propertyTypes.any')}</option>
            <option value="apartment">{t('propertyTypes.apartment')}</option>
            <option value="house">{t('propertyTypes.house')}</option>
            <option value="studio">{t('propertyTypes.studio')}</option>
            <option value="loft">{t('propertyTypes.loft')}</option>
            <option value="townhouse">{t('propertyTypes.townhouse')}</option>
            <option value="other">{t('propertyTypes.other')}</option>
          </select>
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="sort-by" className={LABEL_CLASS}>
            {t('filters.sortBy')}
          </label>
          <select
            id="sort-by"
            className={CONTROL_CLASS}
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            aria-label={t('filters.sortBy')}
            disabled={loading}
          >
            <option value="relevance">{t('sortOptions.relevance')}</option>
            <option value="price">{t('sortOptions.price')}</option>
            <option value="price_per_sqm">{t('sortOptions.pricePerSqm')}</option>
            <option value="area_sqm">{t('sortOptions.area')}</option>
            <option value="year_built">{t('sortOptions.yearBuilt')}</option>
          </select>
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="sort-order" className={LABEL_CLASS}>
            {t('filters.order')}
          </label>
          <select
            id="sort-order"
            className={CONTROL_CLASS}
            value={sortOrder}
            onChange={(e) => setSortOrder(e.target.value)}
            aria-label={t('filters.order')}
            disabled={loading}
          >
            <option value="desc">{t('orderOptions.descending')}</option>
            <option value="asc">{t('orderOptions.ascending')}</option>
          </select>
        </div>
      </div>

      <div className="mt-6 flex flex-col gap-3 border-t border-border pt-4">
        <SaveSearchButton
          filters={{
            query,
            min_price: minPrice.trim() ? Number(minPrice) : undefined,
            max_price: maxPrice.trim() ? Number(maxPrice) : undefined,
            min_rooms: rooms.trim() ? Number(rooms) : undefined,
            property_type: propertyType.trim() || undefined,
          }}
          query={query}
          className="w-full justify-center"
        />

        <ExportPanel model={model} />
      </div>
    </aside>
  );
}
