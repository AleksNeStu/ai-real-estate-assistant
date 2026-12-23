/**
 * The agency: who is in it, who may come in, and what its people offer.
 *
 * Part of the `@/lib/types` package.
 */

import type { AgentProperty } from './workspace';

export type AgencyRole = 'owner' | 'agent' | 'viewer';
export type InvitedRole = Exclude<AgencyRole, 'owner'>;

export interface AgencyMember {
  /** The membership, not the account. */
  id: string;
  name?: string | null;
  /** Only an owner sees it. */
  email?: string | null;
  role: AgencyRole;
  me: boolean;
}

export interface AgencyInvitation {
  id: string;
  role: InvitedRole;
  expires_at: string;
}

export interface AgencyInvitationLink extends AgencyInvitation {
  /** Shown once: nothing can show it again. */
  token: string;
}

/** The agency as the reader sees it. Without one, everything in it is empty. */
export interface Agency {
  agency?: { name: string } | null;
  my_role?: AgencyRole | null;
  may_open: boolean;
  members: AgencyMember[];
  invitations: AgencyInvitation[];
}

/** How many listings went to a colleague, and how many had to stay. */
export interface HandOver {
  moved: number;
  stayed: number;
}

export interface AgencyInvitationPreview {
  agency_name: string;
  role: InvitedRole;
}

export interface ColleagueProperty extends AgentProperty {
  agent_name?: string | null;
}

export interface ColleaguePropertyListResponse {
  items: ColleagueProperty[];
  total: number;
  cities: string[];
}
