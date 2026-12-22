/**
 * Market trends, price history, neighbourhood quality, commute and anomaly types.
 *
 * Part of the `@/lib/types` package.
 */

// Neighborhood Quality Index types for TASK-020 and Task #40

/**
 * Detailed information about a single scoring factor
 */
export interface FactorDetail {
  // A factor nobody could measure has no raw value either.
  raw_value: number | null;
  unit: string;
  confidence: number; // 0-1
  data_source: string;
}

/**
 * Comparison of neighborhood to city average
 */
export interface CityComparison {
  percentile: number; // 0-100
  city_average_score: number;
  better_than: string[]; // Factor names where this neighborhood is better
  worse_than: string[]; // Factor names where this neighborhood is worse
}

/**
 * A single Point of Interest near the property
 */
export interface NearbyPOI {
  name?: string | null;
  category: string;
  /** Straight-line distance. null when it was not measured. */
  distance_m?: number | null;
  latitude?: number;
  longitude?: number;
}

/**
 * Grouped POIs by category
 */
export interface NearbyPOIs {
  schools: NearbyPOI[];
  amenities: NearbyPOI[];
  green_spaces: NearbyPOI[];
  transport_stops: NearbyPOI[];
  police_stations: NearbyPOI[];
}

/**
 * Data freshness information for each source
 */
export interface DataFreshness {
  [key: string]: string; // ISO timestamp strings
}

export interface NeighborhoodQualityInput {
  property_id: string;
  latitude?: number;
  longitude?: number;
  city?: string;
  neighborhood?: string;
}

/**
 * Enhanced Neighborhood Quality Result with all 8 scoring factors
 * Core factors (60%): Safety, Schools, Amenities, Walkability, Green Space
 * New factors (40%): Air Quality, Noise Level, Public Transport
 */
export interface NeighborhoodQualityResult {
  property_id: string;
  // A factor that could not be measured carries no score: the reason it
  // carries none is in `components_without_data`.
  overall_score: number | null;
  // Core scores (60% total)
  safety_score: number | null;
  schools_score: number | null;
  amenities_score: number | null;
  walkability_score: number | null;
  green_space_score: number | null;
  // New scores (40% total)
  air_quality_score: number | null;
  noise_level_score: number | null;
  public_transport_score: number | null;
  // Detailed breakdown for each factor
  factor_details?: {
    safety?: FactorDetail;
    schools?: FactorDetail;
    amenities?: FactorDetail;
    walkability?: FactorDetail;
    green_space?: FactorDetail;
    air_quality?: FactorDetail;
    noise_level?: FactorDetail;
    public_transport?: FactorDetail;
  };
  score_breakdown: Record<string, number>;
  data_sources: string[];
  // The factors that could not be measured, and the reason
  components_without_data?: Record<string, string>;
  // New fields for Task #40
  city_comparison?: CityComparison;
  nearby_pois?: NearbyPOIs;
  data_freshness?: DataFreshness;
  latitude?: number;
  longitude?: number;
  city?: string;
  neighborhood?: string;
}

// Price History types for Task #38
export interface PriceSnapshot {
  id: string;
  property_id: string;
  price: number;
  price_per_sqm?: number;
  currency?: string;
  source?: string;
  recorded_at: string;
}

export interface PriceHistory {
  property_id: string;
  snapshots: PriceSnapshot[];
  total: number;
  current_price?: number;
  first_recorded?: string;
  last_recorded?: string;
  price_change_percent?: number;
  trend: 'increasing' | 'decreasing' | 'stable' | 'insufficient_data';
}

export interface MarketTrendPoint {
  period: string;
  start_date: string;
  end_date: string;
  average_price: number;
  median_price: number;
  volume: number;
  avg_price_per_sqm?: number;
  /** The currency the prices of this period are in. */
  currency?: string;
}

export interface MarketTrends {
  city?: string;
  district?: string;
  interval: 'month' | 'quarter' | 'year';
  data_points: MarketTrendPoint[];
  trend_direction: 'increasing' | 'decreasing' | 'stable' | 'insufficient_data';
  change_percent?: number;
  confidence: 'high' | 'medium' | 'low';
}

export interface MarketIndicators {
  city?: string;
  /** `insufficient_data` when the sample is too small to call a direction. */
  overall_trend: 'rising' | 'falling' | 'stable' | 'insufficient_data';
  avg_price_change_1m?: number | null;
  avg_price_change_3m?: number | null;
  avg_price_change_6m?: number | null;
  avg_price_change_1y?: number | null;
  total_listings: number | null;
  /** The catalogue keeps no listing dates, so this is always null today. */
  new_listings_7d: number | null;
  price_drops_7d: number | null;
  hottest_districts: Array<{ name: string; median_price: number | null; count: number | null }>;
  coldest_districts: Array<{ name: string; median_price: number | null; count: number | null }>;
  sample_size?: number | null;
  listing_type?: 'sale' | 'rent';
}

// Area Comparison types for Task #84
export interface AreaInsights {
  city: string;
  property_count: number;
  avg_price: number | null;
  median_price: number | null;
  district?: string | null;
  listing_type?: 'sale' | 'rent';
  avg_price_per_sqm?: number;
  most_common_room_count?: number;
  amenity_availability: Record<string, number>;
  price_comparison?: 'above_average' | 'below_average' | 'average';
  /** The currency the prices are in - the currency of the listings themselves. */
  currency?: string;
}

export interface AreaComparison {
  area1: AreaInsights;
  area2: AreaInsights;
  price_difference: number | null;
  price_difference_percent: number | null;
  cheaper_area: string | null;
  more_properties_area: string | null;
  comparison_timestamp: string;
}

// Task #51: Commute Time Analysis
export type CommuteMode = 'driving' | 'walking' | 'bicycling' | 'transit';

export interface CommuteTimeRequest {
  property_id: string;
  destination_lat: number;
  destination_lon: number;
  mode?: CommuteMode;
  destination_name?: string;
  departure_time?: string; // ISO format
}

export interface CommuteTimeResult {
  property_id: string;
  origin_lat: number;
  origin_lon: number;
  destination_lat: number;
  destination_lon: number;
  destination_name?: string;
  duration_seconds: number;
  duration_text: string; // e.g., "45m"
  distance_meters: number;
  distance_text: string; // e.g., "12.5 km"
  mode: string;
  polyline?: string; // Encoded route for map visualization
  arrival_time?: string;
  departure_time?: string;
}

export interface CommuteTimeResponse {
  result: CommuteTimeResult;
}

export interface CommuteRankingRequest {
  property_ids: string; // Comma-separated property IDs
  destination_lat: number;
  destination_lon: number;
  mode?: CommuteMode;
  destination_name?: string;
  departure_time?: string; // ISO format
}

export interface CommuteRankingResponse {
  destination_name?: string;
  destination_lat: number;
  destination_lon: number;
  mode: string;
  rankings: CommuteTimeResult[];
  count: number;
  fastest_duration_seconds?: number | null;
  slowest_duration_seconds?: number | null;
}

// Saved destination for frequent commute calculations
export interface SavedDestination {
  id: string;
  name: string;
  address?: string;
  latitude: number;
  longitude: number;
  is_default?: boolean;
}

// Task #53: Market Anomaly Detection
export type AnomalyType =
  'price_spike' | 'price_drop' | 'volume_spike' | 'volume_drop' | 'unusual_pattern';

export type AnomalySeverity = 'low' | 'medium' | 'high' | 'critical';

export type AnomalyScope = 'property' | 'city' | 'district' | 'market' | 'region';

export interface MarketAnomaly {
  id: string;
  anomaly_type: AnomalyType;
  severity: AnomalySeverity;
  scope_type: AnomalyScope;
  scope_id: string;
  detected_at: string;
  algorithm: string;
  threshold_used: number;
  metric_name: string;
  expected_value: number;
  actual_value: number;
  deviation_percent: number;
  z_score?: number;
  alert_sent: boolean;
  alert_sent_at?: string;
  dismissed_by?: string;
  dismissed_at?: string;
  context: Record<string, unknown>;
}

export interface AnomalyListResponse {
  anomalies: MarketAnomaly[];
  total: number;
  limit: number;
  offset: number;
}

export interface AnomalyStatsResponse {
  total: number;
  by_severity: Record<string, number>;
  by_type: Record<string, number>;
  undismissed: number;
}

export interface AnomalyDismissRequest {
  dismissed_by?: string;
  reason?: string;
}

export interface AnomalyFilterParams {
  limit?: number;
  offset?: number;
  severity?: AnomalySeverity;
  anomaly_type?: AnomalyType;
  scope_type?: AnomalyScope;
  scope_id?: string;
}
