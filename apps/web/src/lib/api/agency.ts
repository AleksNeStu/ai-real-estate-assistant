/**
 * The agency: its people, the links that let more of them in, and their listings.
 */

import type {
  Agency,
  AgencyInvitationLink,
  AgencyInvitationPreview,
  AgencyMember,
  AgencyRole,
  ColleaguePropertyListResponse,
  HandOver,
  InvitedRole,
  ListingFilters,
} from '../types';

import { searchOf, send } from './workspace';

const member = (id: string) => `/agency/members/${encodeURIComponent(id)}`;

/** The agency of the signed-in agent. Somebody without one gets an empty answer. */
export const getAgency = () => send<Agency>('/agency');

export const openAgency = (name: string) => send<Agency>('/agency', 'POST', { name });

/** Everybody works on their own again, with everything that was theirs. */
export const closeAgency = () => send<void>('/agency', 'DELETE');

export const changeAgencyRole = (id: string, role: AgencyRole) =>
  send<AgencyMember>(member(id), 'PATCH', { role });

/** Take somebody out of the agency, or leave it. */
export const removeAgencyMember = (id: string) => send<void>(member(id), 'DELETE');

/** Make a link for one person. The answer is the only place that has its secret. */
export const inviteToAgency = (role: InvitedRole) =>
  send<AgencyInvitationLink>('/agency/invitations', 'POST', { role });

export const takeInvitationBack = (id: string) =>
  send<void>(`/agency/invitations/${encodeURIComponent(id)}`, 'DELETE');

/** What a link opens, before it is accepted. The secret stays out of the address. */
export const seeInvitation = (token: string) =>
  send<AgencyInvitationPreview>('/agency/join/preview', 'POST', { token });

export const joinAgency = (token: string) => send<Agency>('/agency/join', 'POST', { token });

/** Give somebody's listings to a colleague, photos included. */
export const handListingsOver = (from: string, to: string) =>
  send<HandOver>(`${member(from)}/hand-over`, 'POST', { to });

/** What the colleagues have, the newest first. */
export const listColleagueProperties = (filters: ListingFilters = {}, offset = 0) =>
  send<ColleaguePropertyListResponse>(`/agency/properties?${searchOf(filters, offset)}`);
