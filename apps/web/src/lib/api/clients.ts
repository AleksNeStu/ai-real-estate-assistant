/**
 * The clients of an agent, and what waits for them today.
 */

import { localDay } from '../day';
import type {
  Client,
  ClientAnswer,
  ClientContact,
  ClientCreate,
  ClientListResponse,
  ClientMatches,
  ClientNote,
  ClientStatus,
  ClientWants,
  NextStep,
  Today,
} from '../types';

import { send } from './workspace';

const card = (id: string) => `/me/clients/${encodeURIComponent(id)}`;

/** Everybody something has to be done for today, by the clock of this computer. */
export const getToday = (now = new Date()) =>
  send<Today>(`/me/today?day=${localDay(now)}&utc_offset=${-now.getTimezoneOffset()}`);

/** The next step first. The ones that ended come last. */
export function listClients(q = '', status: ClientStatus | '' = '', offset = 0) {
  const query = new URLSearchParams({ offset: String(offset) });
  if (q) query.set('q', q);
  if (status) query.set('status', status);
  return send<ClientListResponse>(`/me/clients?${query}`);
}

export const getClient = (id: string) => send<Client>(card(id));

export const createClient = (client: ClientCreate) => send<Client>('/me/clients', 'POST', client);

/** Correct who it is. What is named changes, the rest stays. */
export const updateClient = (id: string, change: Partial<ClientContact>) =>
  send<Client>(card(id), 'PATCH', change);

/** The card, the notes, and everything the client sent. */
export const deleteClient = (id: string) => send<void>(card(id), 'DELETE');

export const planNextStep = (id: string, step: NextStep) =>
  send<Client>(`${card(id)}/next-step`, 'PUT', step);

/** What they look for. It replaces what was there. */
export const setClientWants = (id: string, wants: ClientWants) =>
  send<Client>(`${card(id)}/wants`, 'PUT', wants);

/** What fits them, from the agent and from colleagues. */
export const getClientMatches = (id: string) => send<ClientMatches>(`${card(id)}/matches`);

/** Take the messages of a client off the list, and say what happens next. */
export const answerClient = (id: string, answer: ClientAnswer) =>
  send<Client>(`${card(id)}/answered`, 'POST', answer);

export const addClientNote = (id: string, text: string) =>
  send<ClientNote>(`${card(id)}/notes`, 'POST', { text });

export const deleteClientNote = (id: string, noteId: string) =>
  send<void>(`${card(id)}/notes/${encodeURIComponent(noteId)}`, 'DELETE');
