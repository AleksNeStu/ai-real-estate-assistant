/**
 * An agent's own properties, and the shortlists they send to a client.
 */

import type {
  AgentProperty,
  AgentPropertyListResponse,
  AgentPropertyUpdate,
  ProfileResponse,
  SharedShortlistItem,
  SheetImportResponse,
  Shortlist,
  ShortlistCreate,
  ShortlistListResponse,
} from '../types';

import { buildHeaders, buildMultipartHeaders, getApiUrl, handleResponse, safeFetch } from './client';

/** One request in the name of the account. */
export async function send<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await safeFetch(`${getApiUrl()}${path}`, {
    method,
    headers: buildHeaders(),
    credentials: 'include',
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  if (response.status === 204) return undefined as T;
  return handleResponse<T>(response);
}

/** Give the signed-in account the workspace of an agent. */
export const becomeAgent = () => send<ProfileResponse>('/profile/become-agent', 'POST');

/** The agent's own properties, the newest first. */
export function listOwnProperties(words = '', offset = 0): Promise<AgentPropertyListResponse> {
  const query = new URLSearchParams({ offset: String(offset) });
  if (words) query.set('q', words);
  return send(`/me/properties?${query}`);
}

/** Bring a sheet in. The two answers are for the rows that do not say it. */
export async function importOwnProperties(
  file: File,
  listingType: string,
  currency: string
): Promise<SheetImportResponse> {
  const form = new FormData();
  form.append('file', file, file.name);
  form.append('listing_type', listingType);
  form.append('currency', currency);
  const response = await safeFetch(`${getApiUrl()}/me/properties/import`, {
    method: 'POST',
    headers: buildMultipartHeaders(),
    credentials: 'include',
    body: form,
  });
  return handleResponse<SheetImportResponse>(response);
}

/** Correct the facts that are named, and leave the others alone. */
export const updateOwnProperty = (id: string, change: AgentPropertyUpdate) =>
  send<AgentProperty>(`/me/properties/${encodeURIComponent(id)}`, 'PATCH', change);

export const createShortlist = (shortlist: ShortlistCreate) =>
  send<Shortlist>('/shortlists', 'POST', shortlist);

export const listShortlists = () => send<ShortlistListResponse>('/shortlists');

export const getShortlist = (id: string) =>
  send<Shortlist>(`/shortlists/${encodeURIComponent(id)}`);

/** Give the shortlist a link that opens without an account. A shortlist has one link. */
export const shareShortlist = async (id: string): Promise<string> =>
  (await send<{ share_token: string }>(`/shortlists/${encodeURIComponent(id)}/share`, 'POST'))
    .share_token;

/** Take the link back. It stops working at once. */
export const stopSharingShortlist = (id: string) =>
  send<void>(`/shortlists/${encodeURIComponent(id)}/share`, 'DELETE');

/** The answer of the client. The link is the whole permission. */
export const reactToSharedProperty = (token: string, itemId: string, liked: boolean) =>
  send<SharedShortlistItem>(
    `/shortlists/shared/${encodeURIComponent(token)}/items/${encodeURIComponent(itemId)}`,
    'PUT',
    { liked }
  );
