import type { PlaceFigures } from '@/lib/api/places';
import type { SearchParsed, SearchResultItem } from '@/lib/types';

/**
 * The data the walkthrough shows: a snapshot of what the demo answered.
 *
 * The landing never calls the model or the catalogue to draw its first
 * screen - a live call made the hero wait, and a hero that waits shifts. So
 * the walkthrough renders the product's own components over a snapshot of
 * the demo's own answers, taken from the running deployment:
 *
 * - the search: `POST /api/v1/search` with the demo question below;
 * - the register: `GET /api/v1/places/krakow` (Rejestr Cen Nieruchomości).
 *
 * The listings are the seeded demo catalogue, not real offers - the panel
 * says so. The register figures are real.
 */
export const SNAPSHOT_TAKEN = '2026-12-16';

export const DEMO_QUESTION = '2-bedroom apartment in Kraków under 500k';

export const DEMO_PARSED: SearchParsed = {
  city: 'Kraków',
  max_price: 500000,
  rooms: 2,
  property_type: 'apartment',
  listing_type: 'sale',
};

export const DEMO_COUNT = 3;

/** The seeded rows carry no amenity flags; the type asks for them. */
const NO_AMENITIES = {
  has_parking: false,
  has_garden: false,
  has_pool: false,
  has_garage: false,
  has_bike_room: false,
} as const;

export const DEMO_RESULTS: SearchResultItem[] = [
  {
    score: 1,
    property: {
      id: 'prop-0105',
      title: 'Renovated two-room apartment in Old Town',
      city: 'Kraków',
      district: 'Old Town',
      country: 'Poland',
      address: 'Old Town, Kraków, Poland',
      property_type: 'apartment',
      listing_type: 'sale',
      rooms: 2,
      area_sqm: 45,
      price: 247000,
      currency: 'PLN',
      ...NO_AMENITIES,
    },
  },
  {
    score: 0.97,
    property: {
      id: 'prop-0026',
      title: 'Two-room apartment in Old Town',
      city: 'Kraków',
      district: 'Old Town',
      country: 'Poland',
      address: 'Old Town, Kraków, Poland',
      property_type: 'apartment',
      listing_type: 'sale',
      rooms: 2,
      area_sqm: 60,
      price: 330000,
      currency: 'PLN',
      ...NO_AMENITIES,
    },
  },
  {
    score: 0.94,
    property: {
      id: 'prop-0097',
      title: 'Renovated three-room apartment in Kazimierz',
      city: 'Kraków',
      district: 'Kazimierz',
      country: 'Poland',
      address: 'Kazimierz, Kraków, Poland',
      property_type: 'apartment',
      listing_type: 'sale',
      rooms: 3,
      area_sqm: 75,
      price: 462000,
      currency: 'PLN',
      ...NO_AMENITIES,
    },
  },
];

export const DEMO_REGISTER: PlaceFigures = {
  place: 'Kraków',
  slug: 'krakow',
  district: '',
  district_slug: '',
  median_price_per_sqm: 14919.453346959399,
  first_quartile_price_per_sqm: 12792.397660818713,
  third_quartile_price_per_sqm: 17368.89833879492,
  currency: 'PLN',
  source: 'rcn',
  confidence: 'high',
  sample_size: 6414,
  registered_count: 10037,
  comparison_area: 'Kraków',
  period_start: '2026-05-25',
  period_end: '2026-11-19',
  notes: [],
  comparables: [],
  districts: [],
};
