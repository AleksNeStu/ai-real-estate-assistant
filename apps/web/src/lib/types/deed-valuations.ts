/**
 * A valuation from registered deeds, for its agent and for whoever has its link.
 *
 * Part of the `@/lib/types` package.
 */

/** `primary` is what developers sold. */
export type DeedMarket = 'secondary' | 'primary' | 'any';

export interface ValuedFlat {
  city: string;
  street: string;
  number: string;
  area_sqm: number;
  market: DeedMarket;
}

/** What is asked for: with the county when several towns have the name. */
export interface FlatToValue extends ValuedFlat {
  county?: string;
}

/** One of several towns of a name, as the API offers them. */
export interface TownChoice {
  county: string;
  /** Nothing for a city that is a county of its own. */
  county_name: string | null;
  voivodeship: string;
  sales: number;
}

/** What the register has of a county. */
export interface CountyCoverage {
  code: string;
  name: string;
  voivodeship: string;
  /** `no_town`: its sales are published without the town. */
  state: 'loaded' | 'no_town' | 'not_loaded';
}

export interface Deed {
  id: string;
  address: string;
  sold_on: string;
  area_sqm: number;
  price: number;
  price_per_sqm: number;
  market?: 'secondary' | 'primary' | null;
  rooms?: number | null;
  floor?: number | null;
  /** Metres in a straight line, when known. */
  distance?: number | null;
  /** The number of the deed in the register. */
  reference: string;
  /** The estimate stands on it. */
  used: boolean;
  /** Why the agent left it out. */
  left_out?: string | null;
}

/** How far such estimates were from the prices that were paid. Parts of one, not percents. */
export interface ValuationAccuracy {
  tested: number;
  answered: number;
  median_error: number;
  within_10: number;
  within_20: number;
  in_range: number;
}

/** What the deeds say. All of it can be computed again from the ones that are `used`. */
export interface ValuationFigures extends ValuedFlat {
  valued_on: string;
  /** Whether the street was found. Without it the whole city was compared. */
  located: boolean;
  /** Null: there are not enough deeds. */
  estimate?: number | null;
  low?: number | null;
  high?: number | null;
  price_per_sqm?: number | null;
  used_count: number;
  enough: number;
  first_day?: string | null;
  last_day?: string | null;
  farthest?: number | null;
  deeds: Deed[];
  /** Of the county of the flat. */
  accuracy?: ValuationAccuracy | null;
  /** Which of the towns of this name it is. */
  county_name?: string | null;
  voivodeship?: string | null;
}

export interface DeedValuation extends ValuationFigures {
  id: string;
  share_token?: string | null;
  created_at: string;
}

export interface DeedValuationSummary extends ValuedFlat {
  id: string;
  valued_on: string;
  estimate?: number | null;
  shared: boolean;
}

export interface DeedValuationListResponse {
  items: DeedValuationSummary[];
  total: number;
}

/** What stands at the head of a report. */
export interface AgentBrand {
  company?: string | null;
  person?: string | null;
  phone?: string | null;
  email?: string | null;
  has_logo: boolean;
}

export type AgentBrandUpdate = Omit<AgentBrand, 'has_logo'>;

export interface SharedValuation extends ValuationFigures {
  brand: AgentBrand;
}

export type ReportLanguage = 'pl' | 'en';
