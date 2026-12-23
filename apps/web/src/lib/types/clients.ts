/**
 * The clients of an agent, and what waits for them today.
 *
 * Part of the `@/lib/types` package.
 */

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

/** The card. */
export interface Client extends ClientSummary {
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
  kind: 'enquiry' | 'viewing_request' | 'viewing' | 'step';
  enquiry?: ClientEnquiry | null;
  viewing?: ClientViewing | null;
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
