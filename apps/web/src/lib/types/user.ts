/**
 * User profile, notification, activity and saved-item types.
 *
 * Part of the `@/lib/types` package.
 */

import type { Property } from './property';

export interface NotificationSettings {
  email_enabled: boolean;
  saved_search_enabled: boolean;
  new_listings_enabled: boolean;
  price_alerts_enabled: boolean;
  /** Percent. */
  price_drop_threshold: number;
  alert_frequency: 'instant' | 'daily' | 'weekly';
  daily_digest_time: string;
  weekly_digest_day: string;
  quiet_hours_start: string | null;
  quiet_hours_end: string | null;
  unsubscribed_at: string | null;
}

export type NotificationSettingsUpdate = Partial<Omit<NotificationSettings, 'unsubscribed_at'>>;

export interface NotificationTestResponse {
  sent: boolean;
  reason?: 'no_mail_server' | 'refused' | null;
}

// Saved Search types
export type AlertFrequency = 'instant' | 'daily' | 'weekly' | 'none';

export interface SavedSearch {
  id: string;
  user_id: string;
  name: string;
  description?: string;
  filters: Record<string, unknown>;
  alert_frequency: AlertFrequency;
  is_active: boolean;
  notify_on_new: boolean;
  notify_on_price_drop: boolean;
  created_at: string;
  updated_at: string;
  last_used_at?: string;
  use_count: number;
}

export interface SavedSearchCreate {
  name: string;
  description?: string;
  filters: Record<string, unknown>;
  alert_frequency?: AlertFrequency;
  notify_on_new?: boolean;
  notify_on_price_drop?: boolean;
}

export interface SavedSearchUpdate {
  name?: string;
  description?: string;
  filters?: Record<string, unknown>;
  alert_frequency?: AlertFrequency;
  is_active?: boolean;
  notify_on_new?: boolean;
  notify_on_price_drop?: boolean;
}

export interface SavedSearchListResponse {
  items: SavedSearch[];
  total: number;
}

// Filter Preset types
export interface FilterPreset {
  id: string;
  user_id: string;
  name: string;
  description?: string;
  filters: Record<string, unknown>;
  is_default: boolean;
  last_used_at?: string;
  use_count: number;
  created_at: string;
  updated_at: string;
}

export interface FilterPresetCreate {
  name: string;
  description?: string;
  filters: Record<string, unknown>;
  is_default?: boolean;
}

export interface FilterPresetUpdate {
  name?: string;
  description?: string;
  filters?: Record<string, unknown>;
  is_default?: boolean;
}

export interface FilterPresetListResponse {
  items: FilterPreset[];
  total: number;
}

// Collection types
export interface Collection {
  id: string;
  user_id: string;
  name: string;
  description?: string;
  is_default: boolean;
  created_at: string;
  updated_at: string;
  favorite_count: number;
}

export interface CollectionCreate {
  name: string;
  description?: string;
}

export interface CollectionUpdate {
  name?: string;
  description?: string;
}

export interface CollectionListResponse {
  items: Collection[];
  total: number;
}

// Favorite types
export interface Favorite {
  id: string;
  user_id: string;
  property_id: string;
  collection_id?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface FavoriteWithProperty extends Favorite {
  property?: Property;
  is_available: boolean;
}

export interface FavoriteCreate {
  property_id: string;
  collection_id?: string;
  notes?: string;
}

export interface FavoriteUpdate {
  collection_id?: string;
  notes?: string;
}

export interface FavoriteListResponse {
  items: FavoriteWithProperty[];
  total: number;
  unavailable_count: number;
}

export interface FavoriteCheckResponse {
  is_favorited: boolean;
  favorite_id?: string;
  collection_id?: string;
  notes?: string;
}

// =============================================================================
// User Activity Analytics Types
// =============================================================================

export interface UserActivitySummary {
  period_start: string;
  period_end: string;
  total_searches: number;
  total_property_views: number;
  total_property_clicks: number;
  total_tool_uses: number;
  total_exports: number;
  total_favorites: number;
  unique_sessions: number;
  avg_processing_time_ms?: number;
  top_tools: Array<{ tool_name: string; count: number }>;
  top_search_cities: Array<{ city: string; count: number }>;
  visitors_by_locale: Array<{ locale: string; visitors: number }>;
  event_counts_by_day: Array<{ date: string; count: number }>;
}

export interface UserActivityTrendPoint {
  date: string;
  searches: number;
  property_views: number;
  tool_uses: number;
  exports: number;
}

export interface UserActivityTrendsResponse {
  trends: UserActivityTrendPoint[];
  interval: string;
}

// =============================================================================
// User Profile Management Types
// =============================================================================

export interface ProfileUpdate {
  full_name?: string;
  phone?: string;
  bio?: string;
  timezone?: string;
  language?: string;
}

export interface ProfileResponse {
  id: string;
  email: string;
  full_name: string | null;
  phone: string | null;
  avatar_url: string | null;
  timezone: string;
  language: string;
  bio: string | null;
  privacy_settings: PrivacySettings;
  is_active: boolean;
  is_verified: boolean;
  role: string;
  created_at: string;
  last_login_at: string | null;
  gdpr_consent_at: string | null;
}

export interface PrivacySettings {
  profile_visible: boolean;
  activity_visible: boolean;
  show_email: boolean;
  show_phone: boolean;
  allow_contact: boolean;
}

export interface AvatarUploadResponse {
  avatar_url: string;
  message: string;
}
