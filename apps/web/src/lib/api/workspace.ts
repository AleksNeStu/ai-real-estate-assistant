/**
 * An agent's own properties, and the shortlists they send to a client.
 */

import type {
  AgentProperty,
  AgentPropertyCreate,
  AgentPropertyListResponse,
  AgentPropertyUpdate,
  ListingsFormat,
  ListingFilters,
  ListingPhoto,
  PhotoKind,
  ProfileResponse,
  SharedShortlistItem,
  SheetAnswers,
  SheetImportResponse,
  SheetPreview,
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

/** The filters that say something, as the address of a search. */
export function searchOf(filters: ListingFilters, offset: number): string {
  const query = new URLSearchParams({ offset: String(offset) });
  for (const [name, value] of Object.entries(filters)) if (value) query.set(name, value);
  return query.toString();
}

/** The agent's own properties, the newest first. */
export const listOwnProperties = (filters: ListingFilters = {}, offset = 0) =>
  send<AgentPropertyListResponse>(`/me/properties?${searchOf(filters, offset)}`);

const own = (id: string) => `/me/properties/${encodeURIComponent(id)}`;

export const createOwnProperty = (facts: AgentPropertyCreate) =>
  send<AgentProperty>('/me/properties', 'POST', facts);

/** Correct the facts that are named, and leave the others alone. */
export const updateOwnProperty = (id: string, change: AgentPropertyUpdate) =>
  send<AgentProperty>(own(id), 'PATCH', change);

/** It leaves the shortlists it was in as well. */
export const deleteOwnProperty = (id: string) => send<void>(own(id), 'DELETE');

/** One file in the name of the account, with what is said about it. */
export async function sendFile<T>(
  path: string,
  file: File,
  answers: Record<string, string>,
  method = 'POST'
): Promise<T> {
  const form = new FormData();
  form.append('file', file, file.name);
  for (const [name, value] of Object.entries(answers)) if (value) form.append(name, value);
  const response = await safeFetch(`${getApiUrl()}${path}`, {
    method,
    headers: buildMultipartHeaders(),
    credentials: 'include',
    body: form,
  });
  return handleResponse<T>(response);
}

const answered = ({ mapping, ...answers }: SheetAnswers) => ({
  ...answers,
  mapping: mapping ? JSON.stringify(mapping) : '',
});

/** What an import of the sheet would do. Nothing is written. */
export const previewSheet = (file: File, answers: SheetAnswers) =>
  sendFile<SheetPreview>('/me/properties/import/preview', file, answered(answers));

/** Bring a sheet in. With `update` the listings that are here change to what it says. */
export const importOwnProperties = (file: File, answers: SheetAnswers, update = false) =>
  sendFile<SheetImportResponse>('/me/properties/import', file, {
    ...answered(answers),
    update: update ? 'true' : '',
  });

/** Where the browser fetches the file from. An archive can be large, so it is not read here. */
export const exportAddress = (format: ListingsFormat) =>
  `${getApiUrl()}/me/properties/export?format=${format}`;

export const addPhoto = (id: string, file: File, kind: PhotoKind) =>
  sendFile<ListingPhoto>(`${own(id)}/photos`, file, { kind });

/** Put the photos in this order. The first one is the cover. */
export const arrangePhotos = (id: string, ids: string[]) =>
  send<ListingPhoto[]>(`${own(id)}/photos`, 'PUT', { ids });

export const deletePhoto = (id: string, photoId: string) =>
  send<void>(`${own(id)}/photos/${encodeURIComponent(photoId)}`, 'DELETE');

/** Where a picture is. An `img` asks for it with the session of the reader. */
export const photoAddress = (id: string, photoId: string, size: 'small' | 'large' = 'small') =>
  `${getApiUrl()}${own(id)}/photos/${encodeURIComponent(photoId)}?size=${size}`;

/** The same for the reader of a link. The link is the whole permission. */
export const sharedPhotoAddress = (
  token: string,
  photoId: string,
  size: 'small' | 'large' = 'small'
) =>
  `${getApiUrl()}/shortlists/shared/${encodeURIComponent(token)}/photos/${encodeURIComponent(photoId)}?size=${size}`;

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
