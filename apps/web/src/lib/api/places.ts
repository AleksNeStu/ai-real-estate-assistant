/**
 * The place pages: what the official register holds for a city or a district.
 *
 * A place has no flat to price, so there is no estimate here - there is the
 * price a square metre costs there, the registered sales that figure is
 * measured on, the period those sales cover and the sales themselves. The
 * four belong together, and the endpoint always sends them together.
 */

import type { ValuationComparable } from './tools';

/** One district of a city, and the link that names it. */
export interface PlaceDistrict {
  name: string;
  slug: string;
}

/** A place with a page: one of the big cities with its districts, a town or a county. */
export interface PlaceSummary {
  name: string;
  slug: string;
  register_city: string;
  kind: 'city' | 'county';
  /** The voivodeship. */
  region: string;
  /** Resales of the last two years. */
  sales: number;
  last_sale: string | null;
  districts: PlaceDistrict[];
}

/** The places of this deployment. */
export interface PlaceCatalogue {
  places: PlaceSummary[];
}

/** A median, and the sales it is from. */
interface PriceOfAGroup {
  median_price_per_sqm: number;
  sales: number;
}

/** What the register says about a place, and on what evidence. */
export interface PlaceFigures {
  place: string;
  slug: string;
  kind: 'city' | 'county';
  /** The voivodeship. */
  region: string;
  district: string;
  district_slug: string;
  /** The streets a district is measured on: the register names streets and no districts. */
  streets?: string[];
  median_price_per_sqm: number | null;
  first_quartile_price_per_sqm: number | null;
  third_quartile_price_per_sqm: number | null;
  currency: string;
  source: string;
  confidence: string | null;
  sample_size: number;
  registered_count: number | null;
  comparison_area: string | null;
  period_start: string | null;
  period_end: string | null;
  notes: string[];
  comparables: ValuationComparable[];
  districts: PlaceDistrict[];
  /** From, and up to but not including. The last size has no end. */
  by_size: (PriceOfAGroup & { area_from: number; area_to: number | null })[];
  /** The last twelve months, then the twelve before; empty when one of them is thin. */
  by_year: (PriceOfAGroup & { first_day: string; last_day: string })[];
  /** Of a county. A town without a slug has no page. */
  towns: (PriceOfAGroup & { name: string; slug: string })[];
  /** The county of a town, when it has a page. */
  county: PlaceDistrict | null;
  /** How far the full analysis was from the prices paid in this county. */
  accuracy: { tested: number; answered: number; median_error: number } | null;
}
