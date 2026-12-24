/**
 * Valuations an agent makes from registered deeds, and the letterhead they go out under.
 */

import type {
  AgentBrand,
  AgentBrandUpdate,
  CountyCoverage,
  DeedValuation,
  DeedValuationListResponse,
  FlatToValue,
  ReportLanguage,
} from '../types';

import { getApiUrl } from './client';
import { send, sendFile } from './workspace';

const one = (id: string) => `/me/valuations/${encodeURIComponent(id)}`;
const deed = (id: string, deedId: string) => `${one(id)}/left-out/${encodeURIComponent(deedId)}`;

/** Take the deeds most like the flat as they are today. */
export const createValuation = (flat: FlatToValue) =>
  send<DeedValuation>('/me/valuations', 'POST', flat);

/** What the register has of every county. Anybody may ask. */
export const getRegisterCoverage = () =>
  send<{ counties: CountyCoverage[] }>('/valuations/coverage');

/** The newest first. */
export const listValuations = (offset = 0) =>
  send<DeedValuationListResponse>(`/me/valuations?offset=${offset}`);

export const getValuation = (id: string) => send<DeedValuation>(one(id));

/** Its link stops working at once. */
export const deleteValuation = (id: string) => send<void>(one(id), 'DELETE');

/** The next most alike takes its place. The reason stands in the report. */
export const leaveDeedOut = (id: string, deedId: string, reason: string) =>
  send<DeedValuation>(deed(id, deedId), 'PUT', { reason });

export const takeDeedBackIn = (id: string, deedId: string) =>
  send<DeedValuation>(deed(id, deedId), 'DELETE');

/** Give the report a link that opens without an account. A report has one link. */
export const shareValuation = (id: string) => send<DeedValuation>(`${one(id)}/share`, 'POST');

export const stopSharingValuation = (id: string) =>
  send<DeedValuation>(`${one(id)}/share`, 'DELETE');

/** Where the browser fetches the paper from. */
export const valuationPaper = (id: string, language: ReportLanguage) =>
  `${getApiUrl()}${one(id)}/pdf?language=${language}`;

/** The same for the reader of a link. The link is the whole permission. */
export const sharedValuationPaper = (token: string, language: ReportLanguage) =>
  `${getApiUrl()}/valuations/shared/${encodeURIComponent(token)}/pdf?language=${language}`;

export const getBrand = () => send<AgentBrand>('/me/brand');

export const updateBrand = (brand: AgentBrandUpdate) => send<AgentBrand>('/me/brand', 'PUT', brand);

export const setBrandLogo = (file: File) => sendFile<AgentBrand>('/me/brand/logo', file, {}, 'PUT');

export const removeBrandLogo = () => send<AgentBrand>('/me/brand/logo', 'DELETE');
