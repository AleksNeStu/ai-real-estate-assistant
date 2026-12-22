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
export const SNAPSHOT_TAKEN = '2026-12-22';

export const DEMO_QUESTION = 'Apartment with a balcony in Kraków under 700k';

export const DEMO_PARSED: SearchParsed = {
  city: 'Kraków',
  max_price: 700000,
  property_type: 'apartment',
  listing_type: 'sale',
};

export const DEMO_COUNT = 20;

/** The seeded rows carry no amenity flags; the type asks for them. */
const NO_AMENITIES = {
  has_parking: false,
  has_garden: false,
  has_pool: false,
  has_garage: false,
  has_bike_room: false,
} as const;

/**
 * The first four answers, in the server's order. They are also every answer
 * with a known position: the rest are register deeds, which name a street and
 * no coordinates, so the map honestly draws four of twenty.
 */
export const DEMO_RESULTS: SearchResultItem[] = [
  {
    score: 0.794,
    property: {
      id: 'prop-0049',
      title: 'Sunny three-room apartment with a balcony in Zwierzyniec',
      city: 'Kraków',
      district: 'Zwierzyniec',
      country: 'Poland',
      address: 'ul. Stradomska 75, Zwierzyniec, Kraków, Poland',
      latitude: 50.071515,
      longitude: 19.925647,
      property_type: 'apartment',
      listing_type: 'sale',
      rooms: 3,
      area_sqm: 80,
      price: 517000,
      currency: 'PLN',
      ...NO_AMENITIES,
    },
  },
  {
    score: 0.783,
    property: {
      id: 'prop-0145',
      title: 'Sunny two-room apartment with a balcony in Zwierzyniec',
      city: 'Kraków',
      district: 'Zwierzyniec',
      country: 'Poland',
      address: 'ul. Błonia 44, Zwierzyniec, Kraków, Poland',
      latitude: 50.06913,
      longitude: 19.923607,
      property_type: 'apartment',
      listing_type: 'sale',
      rooms: 2,
      area_sqm: 55,
      price: 372000,
      currency: 'PLN',
      ...NO_AMENITIES,
    },
  },
  {
    score: 0.505,
    property: {
      id: 'prop-0065',
      title: 'Renovated four-room apartment in Zwierzyniec',
      city: 'Kraków',
      district: 'Zwierzyniec',
      country: 'Poland',
      address: 'ul. Zwierzyniecka 28, Zwierzyniec, Kraków, Poland',
      latitude: 50.065623,
      longitude: 19.918205,
      property_type: 'apartment',
      listing_type: 'sale',
      rooms: 4,
      area_sqm: 115,
      price: 640000,
      currency: 'PLN',
      ...NO_AMENITIES,
    },
  },
  {
    score: 0.5,
    property: {
      id: 'prop-0177',
      title: 'Renovated four-room apartment in Zwierzyniec',
      city: 'Kraków',
      district: 'Zwierzyniec',
      country: 'Poland',
      address: 'ul. Gdańska 59, Zwierzyniec, Kraków, Poland',
      latitude: 50.075168,
      longitude: 19.919868,
      property_type: 'apartment',
      listing_type: 'sale',
      rooms: 4,
      area_sqm: 110,
      price: 673000,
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
  median_price_per_sqm: 14955.75221238938,
  first_quartile_price_per_sqm: 12881.020951396944,
  third_quartile_price_per_sqm: 17421.602787456446,
  currency: 'PLN',
  source: 'rcn',
  confidence: 'high',
  sample_size: 7238,
  registered_count: 10069,
  comparison_area: 'Kraków',
  period_start: '2026-07-09',
  period_end: '2026-12-04',
  notes: [],
  comparables: [],
  districts: [],
};
