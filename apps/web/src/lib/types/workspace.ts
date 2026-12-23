/**
 * What an agent works with: their own properties, and the shortlists they send.
 *
 * Part of the `@/lib/types` package.
 */

/** What can be said about a property. A fact nobody stated is null. */
export interface PropertyFacts {
  title?: string | null;
  description?: string | null;
  city?: string | null;
  district?: string | null;
  property_type?: string | null;
  listing_type?: string | null;
  price?: number | null;
  currency?: string | null;
  area_sqm?: number | null;
  rooms?: number | null;
  floor?: number | null;
  total_floors?: number | null;
  year_built?: number | null;
  has_parking?: boolean | null;
  has_garden?: boolean | null;
  has_garage?: boolean | null;
  is_furnished?: boolean | null;
  has_balcony?: boolean | null;
  has_elevator?: boolean | null;
  /** Paid every month on top of the price or the rent, in the currency of the listing. */
  monthly_costs?: number | null;
  energy_rating?: EnergyClass | null;
  /** The day the agent last checked that all of this is still true. */
  confirmed_on?: string | null;
}

export type EnergyClass = 'A+' | 'A' | 'B' | 'C' | 'D' | 'E' | 'F' | 'G';

/** How much of the address a client is told. */
export type LocationPrecision = 'exact' | 'street' | 'district' | 'city';

export interface AgentProperty extends PropertyFacts {
  id: string;
  reference?: string | null;
  address?: string | null;
  location_precision?: LocationPrecision | null;
}

export type AgentPropertyUpdate = PropertyFacts & {
  /** The agent's own number. No two listings share one. */
  reference?: string | null;
  address?: string | null;
  location_precision?: LocationPrecision | null;
};

/** A listing written by hand: it is somewhere, is something, and is for sale or for rent. */
export type AgentPropertyCreate = AgentPropertyUpdate & {
  city: string;
  property_type: string;
  listing_type: string;
};

export interface AgentPropertyListResponse {
  items: AgentProperty[];
  total: number;
  /** Every city there is, whatever was searched for. */
  cities: string[];
}

export interface SheetRowError {
  /** The number the sheet shows. */
  row: number;
  field: string;
  reason: string;
}

export interface SheetImportResponse {
  imported: number;
  /** Were here before, and say what the sheet says now. */
  updated: number;
  already_there: number;
  errors: SheetRowError[];
  /** Cells nobody could read. Their rows came in without them. */
  unclear: SheetRowError[];
  ignored_columns: string[];
}

/** A column of a sheet, and the fact it is read as. Without one it is left out. */
export interface SheetColumn {
  index: number;
  header: string;
  samples: string[];
  field?: string | null;
}

/** What an import of the sheet would do. While no column is the city, no row is read. */
export interface SheetPreview {
  columns: SheetColumn[];
  rows: number;
  new: number;
  known: number;
  /** How many of the known ones the sheet says something else about. */
  changed: number;
  errors: SheetRowError[];
  unclear: SheetRowError[];
}

export interface ShortlistCreate {
  name: string;
  property_ids: string[];
}

export interface ShortlistItem {
  id: string;
  liked: boolean;
  reacted_at?: string | null;
  property: AgentProperty;
}

export interface Shortlist {
  id: string;
  name: string;
  /** Set while the shortlist has a link. */
  share_token?: string | null;
  items: ShortlistItem[];
  created_at: string;
}

export interface ShortlistSummary {
  id: string;
  name: string;
  shared: boolean;
  property_count: number;
  liked_count: number;
  created_at: string;
}

export interface ShortlistListResponse {
  items: ShortlistSummary[];
  total: number;
}

/** One property, as the reader of a link sees it. */
export interface SharedShortlistItem extends PropertyFacts {
  id: string;
  liked: boolean;
  /** As much of it as the agent lets be told. */
  address?: string | null;
}

export interface SharedShortlist {
  items: SharedShortlistItem[];
}
