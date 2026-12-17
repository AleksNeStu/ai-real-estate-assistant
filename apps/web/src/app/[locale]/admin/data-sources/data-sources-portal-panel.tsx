'use client';

import { useTranslations } from 'next-intl';
import { Filter, Globe, Loader2 } from 'lucide-react';

import { Button } from '@/components/ui/button';
import type { PortalAdapterInfo } from '@/lib/types';

export interface PortalPanelProps {
  loadingPortals: boolean;
  portals: PortalAdapterInfo[];
  selectedPortal: string;
  onSelectedPortalChange: (value: string) => void;
  portalCity: string;
  onPortalCityChange: (value: string) => void;
  portalMinPrice: string;
  onPortalMinPriceChange: (value: string) => void;
  portalMaxPrice: string;
  onPortalMaxPriceChange: (value: string) => void;
  portalMinRooms: string;
  onPortalMinRoomsChange: (value: string) => void;
  portalMaxRooms: string;
  onPortalMaxRoomsChange: (value: string) => void;
  portalPropertyType: string;
  onPortalPropertyTypeChange: (value: string) => void;
  portalListingType: string;
  onPortalListingTypeChange: (value: string) => void;
  portalLimit: number;
  onPortalLimitChange: (value: number) => void;
  sourceName: string;
  onSourceNameChange: (value: string) => void;
  loading: boolean;
  onFetchFromPortal: () => void;
}

/**
 * The portal panel: a listing portal the deployment is configured for, and
 * the filter the operator wants it to answer with.
 */
export function PortalPanel({
  loadingPortals,
  portals,
  selectedPortal,
  onSelectedPortalChange,
  portalCity,
  onPortalCityChange,
  portalMinPrice,
  onPortalMinPriceChange,
  portalMaxPrice,
  onPortalMaxPriceChange,
  portalMinRooms,
  onPortalMinRoomsChange,
  portalMaxRooms,
  onPortalMaxRoomsChange,
  portalPropertyType,
  onPortalPropertyTypeChange,
  portalListingType,
  onPortalListingTypeChange,
  portalLimit,
  onPortalLimitChange,
  sourceName,
  onSourceNameChange,
  loading,
  onFetchFromPortal,
}: PortalPanelProps) {
  const t = useTranslations('pages.admin.dataSources');

  return (
    <div className="flex flex-col gap-4">
      <h2 className="m-0 flex items-center gap-2 text-app font-semibold text-foreground">
        <Globe className="size-4" aria-hidden="true" />
        {t('portal.title')}
      </h2>

      {loadingPortals ? (
        <div className="flex items-center justify-center py-8">
          <Loader2 className="size-5 animate-spin" aria-hidden="true" />
        </div>
      ) : portals.length === 0 ? (
        <p className="m-0 text-app text-muted-foreground">{t('portal.none')}</p>
      ) : (
        <>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="portalSelect" className="text-app font-medium text-foreground">
              {t('portal.label')}
            </label>
            <select
              id="portalSelect"
              className="rounded-md border border-border bg-background px-3 py-2 text-app"
              value={selectedPortal}
              onChange={(e) => onSelectedPortalChange(e.target.value)}
              disabled={loading}
            >
              {portals.map((portal) => (
                <option key={portal.name} value={portal.name} disabled={!portal.configured}>
                  {portal.display_name}
                  {!portal.configured && ` ${t('portal.notConfigured')}`}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1.5">
            <label htmlFor="portalCity" className="text-app font-medium text-foreground">
              {t('portal.city')}
            </label>
            <input
              id="portalCity"
              type="text"
              placeholder={t('portal.cityPlaceholder')}
              value={portalCity}
              onChange={(e) => onPortalCityChange(e.target.value)}
              disabled={loading}
              className="rounded-md border border-border bg-background px-3 py-2 text-app"
            />
          </div>

          <div className="flex flex-col gap-4 border-t border-border pt-4">
            <h3 className="m-0 flex items-center gap-2 text-app font-semibold text-foreground">
              <Filter className="size-4" aria-hidden="true" />
              {t('portal.filters')}
            </h3>

            <div className="grid grid-cols-2 gap-4">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="minPrice" className="text-app font-medium text-foreground">
                  {t('portal.minPrice')}
                </label>
                <input
                  id="minPrice"
                  type="number"
                  min="0"
                  step="100"
                  placeholder={t('portal.minPricePlaceholder')}
                  value={portalMinPrice}
                  onChange={(e) => onPortalMinPriceChange(e.target.value)}
                  disabled={loading}
                  className="rounded-md border border-border bg-background px-3 py-2 text-app"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="maxPrice" className="text-app font-medium text-foreground">
                  {t('portal.maxPrice')}
                </label>
                <input
                  id="maxPrice"
                  type="number"
                  min="0"
                  step="100"
                  placeholder={t('portal.maxPricePlaceholder')}
                  value={portalMaxPrice}
                  onChange={(e) => onPortalMaxPriceChange(e.target.value)}
                  disabled={loading}
                  className="rounded-md border border-border bg-background px-3 py-2 text-app"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="minRooms" className="text-app font-medium text-foreground">
                  {t('portal.minRooms')}
                </label>
                <input
                  id="minRooms"
                  type="number"
                  min="0"
                  step="0.5"
                  placeholder={t('portal.minRoomsPlaceholder')}
                  value={portalMinRooms}
                  onChange={(e) => onPortalMinRoomsChange(e.target.value)}
                  disabled={loading}
                  className="rounded-md border border-border bg-background px-3 py-2 text-app"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="maxRooms" className="text-app font-medium text-foreground">
                  {t('portal.maxRooms')}
                </label>
                <input
                  id="maxRooms"
                  type="number"
                  min="0"
                  step="0.5"
                  placeholder={t('portal.maxRoomsPlaceholder')}
                  value={portalMaxRooms}
                  onChange={(e) => onPortalMaxRoomsChange(e.target.value)}
                  disabled={loading}
                  className="rounded-md border border-border bg-background px-3 py-2 text-app"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="propertyType" className="text-app font-medium text-foreground">
                  {t('portal.propertyType')}
                </label>
                <select
                  id="propertyType"
                  value={portalPropertyType}
                  onChange={(e) => onPortalPropertyTypeChange(e.target.value)}
                  disabled={loading}
                  className="rounded-md border border-border bg-background px-3 py-2 text-app"
                >
                  <option value="">{t('portal.propertyTypeAny')}</option>
                  <option value="apartment">{t('portal.propertyTypeApartment')}</option>
                  <option value="house">{t('portal.propertyTypeHouse')}</option>
                  <option value="studio">{t('portal.propertyTypeStudio')}</option>
                </select>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="listingType" className="text-app font-medium text-foreground">
                  {t('portal.listingType')}
                </label>
                <select
                  id="listingType"
                  value={portalListingType}
                  onChange={(e) => onPortalListingTypeChange(e.target.value)}
                  disabled={loading}
                  className="rounded-md border border-border bg-background px-3 py-2 text-app"
                >
                  <option value="rent">{t('portal.listingTypeRent')}</option>
                  <option value="sale">{t('portal.listingTypeSale')}</option>
                </select>
              </div>
            </div>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="limit" className="text-app font-medium text-foreground">
                {t('portal.maxResults')}
              </label>
              <input
                id="limit"
                type="number"
                min="1"
                max="500"
                value={portalLimit}
                onChange={(e) => onPortalLimitChange(parseInt(e.target.value) || 50)}
                disabled={loading}
                className="rounded-md border border-border bg-background px-3 py-2 text-app"
              />
            </div>
          </div>

          <div className="flex flex-col gap-1.5">
            <label htmlFor="portalSourceName" className="text-app font-medium text-foreground">
              {t('import.sourceName')}
            </label>
            <input
              id="portalSourceName"
              type="text"
              placeholder={t('portal.sourceNamePlaceholder')}
              value={sourceName}
              onChange={(e) => onSourceNameChange(e.target.value)}
              disabled={loading}
              className="rounded-md border border-border bg-background px-3 py-2 text-app"
            />
          </div>

          <div>
            <Button onClick={onFetchFromPortal} disabled={loading}>
              {loading ? (
                <>
                  <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
                  {t('portal.fetching')}
                </>
              ) : (
                <>
                  <Globe className="mr-2 size-4" aria-hidden="true" />
                  {t('portal.action')}
                </>
              )}
            </Button>
          </div>
        </>
      )}
    </div>
  );
}
