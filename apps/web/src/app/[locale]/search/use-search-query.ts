'use client';

import { useState, useMemo, useEffect, useRef } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { searchProperties, ApiError } from '@/lib/api';
import type { SearchParsed, SearchResultItem } from '@/lib/types';
import { extractMapPoints, type PropertyMapPoint } from '@/components/search/property-map-utils';
import { type MapFilterOptions, DEFAULT_CLUSTER_OPTIONS } from '@/components/search/map-controls';
import { useTrackSearchDebounced } from '@/hooks/useLeadTracking';
import { formatPrice, priceCurrency } from '@/lib/format';
import { rememberSearch } from '@/lib/last-search';
import { userErrorMessage } from '@/lib/api/error-message';
import { useCatalogueCities } from './use-catalogue-cities';
import type { MapHandle } from '@/components/search/property-map-utils';
import { SORT_LABEL_KEY, RESULTS_PAGE_SIZE, RESULTS_MAX, DESKTOP_WIDTH } from './search-constants';
import { useExport } from './use-export';
import { usePolygonFilter } from './use-polygon-filter';

/** The types the page has a word for. */
const NAMED_TYPES = new Set(['apartment', 'house', 'studio', 'loft', 'townhouse', 'other']);

/**
 * The state and the behaviour of the search route: the question, the
 * filters, the request, the chips the server applied and the points of the
 * map. The panes only draw what this returns.
 */
export function useSearchQuery() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const locale = useLocale();
  const t = useTranslations('search');
  const tCommon = useTranslations('common');

  const tError = useTranslations('error');
  const tCard = useTranslations('property.card');

  // The cities the catalogue actually holds: the examples and the "not in
  // this catalogue" sentence name them, never a city the demo never had.
  const catalogueCities = useCatalogueCities();
  const exampleQueries = useMemo(() => {
    if (catalogueCities.length === 0) {
      return [t('examples.houseGarden'), t('examples.studioCity'), t('examples.luxuryParking')];
    }
    const [first, second = first, third = first] = catalogueCities;
    return [
      t('examples.twoRoomsIn', { city: first }),
      t('examples.houseGardenIn', { city: second }),
      t('examples.studioIn', { city: third }),
      t('examples.parkingIn', { city: first }),
    ];
  }, [catalogueCities, t]);
  const { trackSearchDebounced, flushSearch } = useTrackSearchDebounced(1000);

  // A pending search must not be lost when the visitor leaves the page.
  useEffect(() => {
    return () => {
      try {
        flushSearch();
      } catch {
        // Tracking is best-effort — never break navigation over it.
      }
    };
  }, [flushSearch]);

  // A link that carries a question - the chips of the landing, the example
  // queries of the empty state - has to land on a search that already holds
  // that question. The parameter is read once, here.
  const [query, setQuery] = useState(() => searchParams.get('q') ?? '');
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<SearchResultItem[]>([]);
  const [total, setTotal] = useState(0);
  const [limit, setLimit] = useState(RESULTS_PAGE_SIZE);
  const [error, setError] = useState<string | null>(null);
  const [requestId, setRequestId] = useState<string | undefined>();
  const [hasSearched, setHasSearched] = useState(false);
  /** What the server says it applied - null on a server that does not report it. */
  const [parsed, setParsed] = useState<SearchParsed | null>(null);
  /** The filters the last request sent, for a server that does not report `parsed`. */
  const [sentFilters, setSentFilters] = useState<Record<string, unknown> | undefined>();
  // The city overview links here with a price range; the range arrives as
  // URL parameters and opens as the filter it names.
  const [minPrice, setMinPrice] = useState<string>(() => {
    const raw = searchParams.get('min_price');
    const value = raw ? Number(raw) : NaN;
    return Number.isFinite(value) && value > 0 ? String(value) : '';
  });
  const [maxPrice, setMaxPrice] = useState<string>(() => {
    const raw = searchParams.get('max_price');
    const value = raw ? Number(raw) : NaN;
    return Number.isFinite(value) && value > 0 ? String(value) : '';
  });
  const [rooms, setRooms] = useState<string>(() => {
    const value = Number(searchParams.get('rooms'));
    return Number.isInteger(value) && value > 0 ? String(value) : '';
  });
  const [propertyType, setPropertyType] = useState<string>(() => searchParams.get('type') ?? '');
  const [sortBy, setSortBy] = useState<string>('relevance');
  const [sortOrder, setSortOrder] = useState<string>('desc');

  /**
   * The currency the listings are priced in. The map and its price bands
   * speak in it - a Polish market is filtered in zloty, not in dollars.
   */
  const resultCurrency = useMemo(
    () => priceCurrency(results.find((item) => item.property?.currency)?.property?.currency),
    [results]
  );
  // The map is a pane of its own, next to the results - so the map is what
  // the route opens on. The switch narrows the route to the list.
  const [viewMode, setViewMode] = useState<'list' | 'map'>('map');
  // The pane that holds the map, so a narrow screen can be brought to it.
  const mapPaneRef = useRef<HTMLElement | null>(null);
  // The first run of the view is not a change: the page did not scroll
  // itself on arrival.
  const firstViewRun = useRef(true);
  // The listing the visitor points at, in the list or on the map: the row and
  // its price chip light up together.
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  // The enhanced map is Mapbox GL, and Mapbox asks for an access token. A
  // deployment without one (the public demo, a self-hoster) must not be
  // offered a switch that opens a map the provider refuses to serve: the
  // style request answers 401 and the visitor gets a grey rectangle. So the
  // switch appears only where the token exists - and the free OpenStreetMap
  // map is what everyone else gets.
  const mapboxToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
  const canUseMapbox = Boolean(mapboxToken);
  const [useMapbox, setUseMapbox] = useState(false);
  const [mapFilterOptions, setMapFilterOptions] = useState<MapFilterOptions>({
    showHeatmap: false,
    heatmapIntensity: 1,
    heatmapMode: 'density',
    showClusters: true,
    clusterOptions: DEFAULT_CLUSTER_OPTIONS,
    priceRange: undefined,
    propertyType: undefined,
  });

  // Handle property marker click on map
  const handlePropertyClick = (point: PropertyMapPoint) => {
    // A marker on the map is a listing, and a listing has a page of its own.
    // The click opens it.
    if (!point.id) return;
    router.push(`/${locale}/property/${point.id}`);
  };

  const mapPoints = useMemo(() => extractMapPoints(results), [results]);

  const filteredMapPoints = useMemo(() => {
    let points = mapPoints;
    if (mapFilterOptions.priceRange) {
      const [min, max] = mapFilterOptions.priceRange;
      points = points.filter((p) => p.price !== undefined && p.price >= min && p.price <= max);
    }
    // The map's own property-type filter: it used to be stored and ignored.
    if (mapFilterOptions.propertyType) {
      const wanted = mapFilterOptions.propertyType.toLowerCase();
      points = points.filter((p) => (p.property_type ?? '').toLowerCase() === wanted);
    }
    return points;
  }, [mapPoints, mapFilterOptions.priceRange, mapFilterOptions.propertyType]);

  /** The prices on the map, for the price bands the map's filter offers. */
  const mapPrices = useMemo(
    () => mapPoints.map((p) => p.price).filter((p): p is number => typeof p === 'number'),
    [mapPoints]
  );

  const {
    enableDrawing,
    setEnableDrawing,
    drawnPolygon,
    setDrawnPolygon,
    handlePolygonDraw,
    handlePolygonClear,
    filteredByPolygon,
  } = usePolygonFilter(filteredMapPoints);

  // The page's own zoom and fit buttons drive whichever map is drawing.
  const [mapHandle, setMapHandle] = useState<MapHandle | null>(null);

  /**
   * The city of the search is the one the server applied - read from the
   * sentence or sent as a filter. It is never guessed from the results: the
   * most common city among the rows said "Kraków" for a question about Rome.
   */
  const city = parsed?.city ?? (sentFilters?.['city'] as string | undefined) ?? undefined;

  const listingsInCity = useMemo(
    () => (city ? results.filter((item) => item.property?.city === city).length : 0),
    [results, city]
  );

  /**
   * The chips of the parsed sentence: what the server applied when it says
   * so, otherwise the filters the request sent. Nothing else is drawn.
   */
  const chips = useMemo(() => {
    if (!hasSearched) return [];
    const applied = {
      city,
      min_price: parsed ? parsed.min_price : (sentFilters?.['min_price'] as number | undefined),
      max_price: parsed ? parsed.max_price : (sentFilters?.['max_price'] as number | undefined),
      rooms: parsed ? parsed.rooms : (sentFilters?.['rooms'] as number | undefined),
      property_type: parsed
        ? parsed.property_type
        : (sentFilters?.['property_type'] as string | undefined),
      listing_type: parsed?.listing_type ?? null,
    };
    const money = (value: number) => formatPrice(value, resultCurrency, locale);
    const list: string[] = [];
    if (applied.city) list.push(t('parsed.city', { value: applied.city }));
    if (typeof applied.min_price === 'number')
      list.push(t('parsed.minPrice', { value: money(applied.min_price) }));
    if (typeof applied.max_price === 'number')
      list.push(t('parsed.maxPrice', { value: money(applied.max_price) }));
    if (typeof applied.rooms === 'number') list.push(t('parsed.rooms', { value: applied.rooms }));
    if (applied.property_type)
      list.push(
        t('parsed.type', {
          value: (NAMED_TYPES.has(applied.property_type)
            ? t(`propertyTypes.${applied.property_type}`)
            : applied.property_type
          ).toLowerCase(),
        })
      );
    if (applied.listing_type)
      list.push(
        t('parsed.listing', {
          value: applied.listing_type === 'rent' ? tCard('rentTag') : tCard('saleTag'),
        })
      );
    return list;
  }, [hasSearched, city, parsed, sentFilters, resultCurrency, locale, t, tCard]);

  /** A place the sentence named that the catalogue does not hold. */
  const unmatchedLocation = parsed?.unmatched_location ?? null;

  const buildFilters = (): { filters?: Record<string, unknown>; error?: string } => {
    const min = minPrice.trim() ? Number(minPrice) : undefined;
    const max = maxPrice.trim() ? Number(maxPrice) : undefined;
    const minRooms = rooms.trim() ? Number(rooms) : undefined;

    if (min !== undefined && Number.isNaN(min)) return { error: t('errors.invalidMinPrice') };
    if (max !== undefined && Number.isNaN(max)) return { error: t('errors.invalidMaxPrice') };
    if (minRooms !== undefined && Number.isNaN(minRooms)) {
      return { error: t('errors.invalidMinRooms') };
    }
    if (min !== undefined && max !== undefined && min > max) {
      return { error: t('errors.minGreaterThanMax') };
    }

    const filters: Record<string, unknown> = {};
    if (min !== undefined) filters['min_price'] = min;
    if (max !== undefined) filters['max_price'] = max;
    if (minRooms !== undefined) filters['rooms'] = minRooms;
    if (propertyType.trim()) filters['property_type'] = propertyType;

    return { filters: Object.keys(filters).length ? filters : undefined };
  };

  const handleSearch = async (e?: React.FormEvent, nextLimit?: number) => {
    e?.preventDefault();
    setLoading(true);
    setError(null);
    setRequestId(undefined);
    setHasSearched(true);
    try {
      if (!query.trim()) {
        setResults([]);
        setTotal(0);
        setError(t('errors.emptyQuery'));
        return;
      }

      const { filters, error: filterError } = buildFilters();
      if (filterError) {
        setResults([]);
        setTotal(0);
        setError(filterError);
        return;
      }

      // The question goes into the address: a reload, a shared link and Back
      // from a listing all return to this search.
      rememberSearch({
        q: query.trim(),
        min_price: minPrice.trim() || undefined,
        max_price: maxPrice.trim() || undefined,
        rooms: rooms.trim() || undefined,
        type: propertyType.trim() || undefined,
      });

      // Lead tracking: record the search intent (debounced, best-effort).
      try {
        trackSearchDebounced(query.trim(), filters);
      } catch {
        // Tracking must never break the search.
      }

      const wanted = nextLimit ?? limit;
      const response = await searchProperties({
        query,
        limit: wanted,
        sort_by: sortBy as 'relevance' | 'price' | 'price_per_sqm' | 'area_sqm' | 'year_built',
        sort_order: sortOrder as 'asc' | 'desc',
        filters,
      });
      setResults(response.results);
      setTotal(response.count ?? response.results.length);
      setLimit(wanted);
      setParsed(response.parsed ?? null);
      setSentFilters(filters);
    } catch (err) {
      setResults([]);
      setTotal(0);
      setParsed(null);
      if (err instanceof ApiError) {
        setError(userErrorMessage(err, tError));
        setRequestId(err.request_id);
      } else {
        setError(t('errors.genericSearch'));
      }
    } finally {
      setLoading(false);
    }
  };

  // A question that arrives in the URL is searched for, once, on arrival.
  // The landing sends people here with a question in the address; landing on
  // an empty search box would throw that away.
  const initialQuery = searchParams.get('q');
  useEffect(() => {
    if (initialQuery) {
      void handleSearch();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const {
    exportFormat,
    setExportFormat,
    exportColumns,
    setExportColumns,
    exportIncludeHeader,
    setExportIncludeHeader,
    csvDelimiter,
    setCsvDelimiter,
    csvDecimal,
    setCsvDecimal,
    exporting,
    exportError,
    handleExport,
  } = useExport({ query, results, sortBy, sortOrder, buildFilters });

  const handleExampleQuery = (exampleQuery: string) => {
    setQuery(exampleQuery);
    setTimeout(() => {
      const form = document.querySelector('form[role="search"]') as HTMLFormElement;
      form?.requestSubmit();
    }, 100);
  };

  const resetFilters = () => {
    setMinPrice('');
    setMaxPrice('');
    setRooms('');
    setPropertyType('');
    setSortBy('relevance');
    setSortOrder('desc');
  };

  /**
   * The next page of the ledger.
   *
   * The search is a ranking, so the next page is more of the same ranking:
   * the request asks for a longer list and the rows the short list left
   * out arrive in it.
   */
  const loadMore = () => {
    void handleSearch(undefined, Math.min(limit + RESULTS_PAGE_SIZE, RESULTS_MAX));
  };

  const sortLabel = t(SORT_LABEL_KEY[sortBy] ?? 'sortOptions.relevance');
  const shownCount = drawnPolygon ? filteredByPolygon.length : filteredMapPoints.length;
  /**
   * The points the map draws.
   *
   * The pane shows what the map shows: a filter that hides every point
   * leaves an empty map, and the pane says so instead of drawing a map
   * with nothing on it.
   */
  const shownMapPoints = drawnPolygon ? filteredByPolygon : filteredMapPoints;
  const showMap = viewMode === 'map';

  /**
   * The narrow screen is brought to the map when the visitor asks for it.
   *
   * On a desktop the map is a column that is always on the screen, so
   * nothing is scrolled. On a phone it stands under the rows, and the
   * visitor who pressed "Map" is answered by seeing the map.
   */
  useEffect(() => {
    if (firstViewRun.current) {
      firstViewRun.current = false;
      return;
    }
    if (!showMap) return;
    if (typeof window === 'undefined') return;
    if (window.innerWidth >= DESKTOP_WIDTH) return;
    mapPaneRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [showMap]);

  return {
    canUseMapbox,
    catalogueCities,
    chips,
    city,
    csvDecimal,
    csvDelimiter,
    drawnPolygon,
    enableDrawing,
    error,
    exampleQueries,
    exportColumns,
    exportError,
    exportFormat,
    exportIncludeHeader,
    exporting,
    filtersOpen,
    handleExampleQuery,
    handleExport,
    handlePolygonClear,
    handlePolygonDraw,
    handlePropertyClick,
    handleSearch,
    hasSearched,
    highlightedId,
    limit,
    listingsInCity,
    loadMore,
    loading,
    mapFilterOptions,
    mapHandle,
    mapPaneRef,
    mapPrices,
    mapboxToken,
    maxPrice,
    minPrice,
    propertyType,
    query,
    requestId,
    resetFilters,
    resultCurrency,
    results,
    rooms,
    setCsvDecimal,
    setCsvDelimiter,
    setDrawnPolygon,
    setEnableDrawing,
    setExportColumns,
    setExportFormat,
    setExportIncludeHeader,
    setFiltersOpen,
    setHighlightedId,
    setMapFilterOptions,
    setMapHandle,
    setMaxPrice,
    setMinPrice,
    setPropertyType,
    setQuery,
    setRooms,
    setSortBy,
    setSortOrder,
    setUseMapbox,
    setViewMode,
    showMap,
    shownCount,
    shownMapPoints,
    sortBy,
    sortLabel,
    sortOrder,
    t,
    tCommon,
    total,
    unmatchedLocation,
    useMapbox,
    viewMode,
  };
}

/** Everything the panes of the search route read and call. */
export type SearchModel = ReturnType<typeof useSearchQuery>;
