/**
 * The clients of an agent, and what waits for them today.
 *
 * Part of the `@/lib/types` package.
 */

import type { ColleagueProperty } from './agency';

export type ClientStatus = 'open' | 'won' | 'lost';

/** What happens next and on which day (`YYYY-MM-DD`), or how it ended. */
export interface NextStep {
  status: ClientStatus;
  next_step?: string | null;
  next_on?: string | null;
}

export interface ClientContact {
  name: string;
  email?: string | null;
  phone?: string | null;
}

export interface ClientCreate extends ClientContact, NextStep {
  note?: string | null;
}

export interface ClientAnswer extends NextStep {
  /** What was written. It is kept on the card. */
  text?: string | null;
}

export interface ClientSummary extends ClientContact {
  id: string;
  status: ClientStatus;
  /** Null while nobody has decided it. */
  next_step?: string | null;
  next_on?: string | null;
}

export interface ClientNote {
  id: string;
  kind: 'note' | 'answer';
  text: string;
  created_at: string;
}

/** A message the client sent through the page of the agent. */
export interface ClientEnquiry {
  id: string;
  /** As the sender wrote it. */
  name: string;
  message: string;
  property_id?: string | null;
  status: string;
  created_at: string;
}

export interface ClientViewing {
  id: string;
  property_id: string;
  status: string;
  proposed_datetime: string;
  confirmed_datetime?: string | null;
  notes?: string | null;
}

export type Amenity =
  | 'has_balcony'
  | 'has_garden'
  | 'has_elevator'
  | 'has_parking'
  | 'has_garage'
  | 'is_furnished';

/** What a client looks for: limits nobody bends, and wishes that decide the order. */
export interface ClientWants {
  listing_type: string;
  /** Any of them. None: anywhere. */
  cities: string[];
  /** Ruled out. */
  not_districts: string[];
  property_types: string[];
  max_price?: number | null;
  currency: string;
  min_area?: number | null;
  max_area?: number | null;
  min_rooms?: number | null;
  max_rooms?: number | null;
  /** Not without them. */
  must: Amenity[];
  /** Wishes. */
  districts: string[];
  nice: Amenity[];
}

/** A limit a listing does not keep, or does not say that it keeps. */
export interface MatchMiss {
  fact: string;
  why: 'over' | 'under' | 'no' | 'unstated' | 'currency';
  /** By how much, in the unit of the fact. */
  by?: number | null;
}

export interface ClientMatch {
  /** `agent_name` is set when it is a colleague's. */
  property: ColleagueProperty;
  fits: string[];
  wishes: string[];
  /** Empty for a match. */
  misses: MatchMiss[];
  /** It is in a shortlist made for them. */
  sent: boolean;
  liked: boolean;
}

export interface ClientMatches {
  matches: ClientMatch[];
  near: ClientMatch[];
  matches_total: number;
  near_total: number;
}

/** A shortlist made for the client, and how much of it they like. */
export interface ClientShortlist {
  id: string;
  name: string;
  shared: boolean;
  property_count: number;
  liked_count: number;
}

/** The card. */
export interface Client extends ClientSummary {
  /** Null while nobody has asked. */
  wants?: ClientWants | null;
  shortlists: ClientShortlist[];
  notes: ClientNote[];
  enquiries: ClientEnquiry[];
  viewings: ClientViewing[];
}

export interface ClientListResponse {
  items: ClientSummary[];
  total: number;
}

/** Why a client is on the list. The one thing it names is filled in. */
export interface TodayReason {
  kind: 'enquiry' | 'viewing_request' | 'viewing' | 'liked' | 'step';
  enquiry?: ClientEnquiry | null;
  viewing?: ClientViewing | null;
  /** The shortlist they said yes in since something was planned. */
  liked?: ClientShortlist | null;
  /** Of a step: how long ago it was due. */
  days_late?: number;
}

export interface TodayItem {
  client: ClientSummary;
  reasons: TodayReason[];
}

export interface Today {
  day: string;
  items: TodayItem[];
  open_clients: number;
  /** The first day after this one with a step. */
  next_on?: string | null;
}
