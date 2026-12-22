/**
 * Property, search, export, listing-generation and catalogue types.
 *
 * Part of the `@/lib/types` package.
 */

export interface Property {
  id?: string;
  title?: string;
  description?: string;
  country?: string;
  region?: string;
  city: string;
  district?: string;
  neighborhood?: string;
  address?: string;
  latitude?: number;
  longitude?: number;
  property_type: 'apartment' | 'house' | 'studio' | 'loft' | 'townhouse' | 'other';
  listing_type: 'rent' | 'sale' | 'room' | 'sublease';
  rooms?: number;
  bathrooms?: number;
  area_sqm?: number;
  floor?: number;
  total_floors?: number;
  year_built?: number;
  energy_rating?: string;
  price?: number;
  currency?: string;
  price_media?: number;
  price_delta?: number;
  deposit?: number;
  negotiation_rate?: 'high' | 'middle' | 'low';
  // null or absent: the source does not say.
  has_parking?: boolean | null;
  has_garden?: boolean | null;
  has_pool?: boolean | null;
  has_garage?: boolean | null;
  has_bike_room?: boolean | null;
  has_elevator?: boolean | null;
  amenities?: string[];
  images?: string[];
  price_per_sqm?: number;
  source_url?: string;
  source_platform?: string;
  scraped_at?: string;
}

export interface SearchResultItem {
  property: Property;
  score: number;
}

export interface SearchResponse {
  results: SearchResultItem[];
  count: number;
  /**
   * What the server actually applied: the filters it read out of the
   * sentence plus the ones the request sent. Older servers do not send it.
   */
  parsed?: SearchParsed | null;
}

/** The filters a search applied, as the server reports them. */
export interface SearchParsed {
  city?: string | null;
  /** A place the sentence named that the catalogue does not hold. */
  unmatched_location?: string | null;
  min_price?: number | null;
  max_price?: number | null;
  rooms?: number | null;
  property_type?: string | null;
  listing_type?: 'sale' | 'rent' | null;
}

export interface SearchRequest {
  query: string;
  limit?: number;
  filters?: Record<string, unknown>;
  alpha?: number;
  lat?: number;
  lon?: number;
  radius_km?: number;
  polygon?: [number, number][];
  sort_by?: 'relevance' | 'price' | 'price_per_sqm' | 'area_sqm' | 'year_built';
  sort_order?: 'asc' | 'desc';
}

export interface AvailableLocationsResponse {
  locations: Record<string, string[]>;
}

export type ExportFormat = 'csv' | 'xlsx' | 'json' | 'md' | 'pdf';

export interface ExportPropertiesRequest {
  format: ExportFormat;
  property_ids?: string[];
  search?: SearchRequest;
  columns?: string[];
  include_header?: boolean;
  csv_delimiter?: string;
  csv_decimal?: string;
  include_summary?: boolean;
  include_statistics?: boolean;
  include_metadata?: boolean;
  pretty?: boolean;
  max_properties?: number | null;
}

export interface ExportSearchRequest {
  format: ExportFormat;
  search: SearchRequest;
}

// Task #54: Listing Generation
export type ListingTone = 'professional' | 'friendly' | 'luxury' | 'engaging';
export type ListingLanguage = 'en' | 'pl' | 'es' | 'de' | 'fr' | 'it' | 'pt' | 'ru';
export type HeadlineStyle = 'catchy' | 'professional' | 'seo';
export type SocialPlatform = 'facebook' | 'instagram' | 'linkedin' | 'twitter';

export interface ListingGenerationRequest {
  property_id: string;
  tone?: ListingTone;
  language?: ListingLanguage;
  generate_description?: boolean;
  generate_headlines?: boolean;
  headline_count?: number;
  headline_style?: HeadlineStyle;
  generate_social?: boolean;
  social_platform?: SocialPlatform;
}

export interface ListingGenerationResult {
  description: string | null;
  headlines: string[] | null;
  social_content: string | null;
  char_counts: Record<string, number>;
  error?: string;
}

// ============================================================================
// CMA (Comparative Market Analysis) Types - Task #85
// ============================================================================

export type CMAStatus = 'draft' | 'completed' | 'expired';

export interface CMAAdjustment {
  category: string;
  description: string;
  subject_value: string | null;
  comp_value: string | null;
  adjustment_percent: number;
  adjustment_amount: number;
  confidence: number;
}

export interface CMAComparable {
  property_id: string;
  address?: string | null;
  city?: string;
  district?: string | null;
  similarity_score: number;
  adjustments: CMAAdjustment[];
  adjusted_price: number;
  currency?: string;
}

export interface CMAValuation {
  estimated_value: number;
  value_range_low: number;
  value_range_high: number;
  confidence_score: number;
  price_per_sqm: number;
}

export interface CMAReportCreate {
  subject_property_id: string;
  comparable_ids?: string[];
  max_distance_km?: number;
  min_comparables?: number;
  max_comparables?: number;
}

/** The report behind a link: the subject and the market are flat, the owner is not named. */
export interface SharedCMAReport {
  id: string;
  status: CMAStatus;
  subject_property_id?: string;
  subject_address?: string | null;
  subject_city?: string | null;
  subject_district?: string | null;
  subject_price?: number | null;
  /** Every amount in the report is in it. */
  subject_currency?: string | null;
  subject_area_sqm?: number | null;
  subject_rooms?: number | null;
  subject_year_built?: number | null;
  subject_property_type?: string;
  comparables: CMAComparable[];
  valuation: CMAValuation;
  market_trend?: string | null;
  market_avg_price_per_sqm?: number | null;
  market_inventory_days?: number | null;
  created_at: string;
  expires_at: string | null;
}

/** The report as its owner sees it. */
export interface CMAReport extends SharedCMAReport {
  user_id: string;
  /** Set while the report has a link. */
  share_token?: string | null;
}

export interface CMAReportListResponse {
  items: CMAReport[];
  total: number;
  page: number;
  page_size: number;
}

/** The sale side of one city in the catalogue. Sales and rents are never mixed. */
export interface CatalogueCitySale {
  count: number;
  median_price: number | null;
  median_price_per_sqm: number | null;
  min_price: number | null;
  max_price: number | null;
}

/** The rent side of one city in the catalogue. */
export interface CatalogueCityRent {
  count: number;
  median_rent: number | null;
}

export interface CatalogueCityStats {
  name: string;
  count: number;
  /** Present once the server splits the catalogue by kind of listing. */
  sale?: CatalogueCitySale | null;
  rent?: CatalogueCityRent | null;
  currency?: string;
  period?: { from: string | null; to: string | null } | null;
}

/** GET /catalogue/stats */
export interface CatalogueStats {
  total: number;
  agents: number;
  cities: CatalogueCityStats[];
  currencies: string[];
}

/** One sale listing of a city, for the overview's price-range control. */
export interface CatalogueCitySaleListing {
  id: string;
  title?: string | null;
  price: number;
  currency?: string | null;
  area_sqm?: number | null;
  rooms?: number | null;
  district?: string | null;
  property_type?: string | null;
  lat?: number | null;
  lon?: number | null;
}

/** GET /catalogue/cities/{city}/sales */
export interface CatalogueCitySaleListings {
  city: string;
  currency?: string | null;
  listings: CatalogueCitySaleListing[];
}
