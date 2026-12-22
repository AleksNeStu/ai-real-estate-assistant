/**
 * A visitor's own provider key.
 *
 * It lives in this browser tab and nowhere else: `sessionStorage` is gone when
 * the tab is closed, and the server uses the key for the request it came with
 * and keeps nothing. It is sent only to the endpoints that reach a model.
 */

import { useSyncExternalStore } from 'react';

export interface OwnModelKey {
  /** The provider's id, one of `capabilities.llm.own_key_providers`. */
  provider: string;
  key: string;
}

const STORAGE_KEY = 'aire.model-key';
const CHANGED = 'aire:model-key';

// The parsed value of what the storage holds, so a render that changes nothing
// gets the same object back.
let cached: { raw: string | null; value: OwnModelKey | null } = { raw: null, value: null };

export function readOwnModelKey(): OwnModelKey | null {
  if (typeof window === 'undefined') return null;
  let raw: string | null = null;
  try {
    raw = window.sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
  if (raw === cached.raw) return cached.value;
  let value: OwnModelKey | null = null;
  try {
    const parsed = raw ? (JSON.parse(raw) as Partial<OwnModelKey>) : null;
    if (parsed && typeof parsed.provider === 'string' && typeof parsed.key === 'string') {
      value = { provider: parsed.provider, key: parsed.key };
    }
  } catch {
    value = null;
  }
  cached = { raw, value };
  return value;
}

export function saveOwnModelKey(value: OwnModelKey): void {
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(value));
  } catch {
    // A browser without storage cannot keep the key; nothing else to do.
  }
  window.dispatchEvent(new Event(CHANGED));
}

export function forgetOwnModelKey(): void {
  try {
    window.sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Nothing was kept.
  }
  window.dispatchEvent(new Event(CHANGED));
}

/** The headers of a request that may answer on the visitor's own key. */
export function ownModelHeaders(): Record<string, string> {
  const own = readOwnModelKey();
  return own ? { 'X-Model-Provider': own.provider, 'X-Model-Key': own.key } : {};
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener(CHANGED, onChange);
  return () => window.removeEventListener(CHANGED, onChange);
}

export function useOwnModelKey(): OwnModelKey | null {
  return useSyncExternalStore(subscribe, readOwnModelKey, () => null);
}
