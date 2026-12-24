/**
 * The readable part of an error body - no imports, so the client can use it
 * without a cycle.
 */

/** A short, single-line text with no markup and no JSON. */
export function isPlainSentence(text: string): boolean {
  const value = text.trim();
  if (!value || value.length > 200) return false;
  if (/[<>{}[\]]/.test(value)) return false;
  return !value.includes('\n');
}

/**
 * The readable form of an error body.
 *
 * FastAPI answers a validation failure with a list of `{loc, msg}` objects;
 * a proxy answers a 502 with an HTML page. Neither belongs in a message.
 */
export function readableDetail(body: string, status: number): string {
  const fallback = `HTTP ${status}`;
  const text = body.trim();
  if (!text) return fallback;
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return isPlainSentence(text) ? text : fallback;
  }
  if (!parsed || typeof parsed !== 'object') return fallback;
  const record = parsed as { detail?: unknown; message?: unknown; error?: unknown };
  const detail = record.detail;
  if (typeof detail === 'string' && detail.trim()) return detail.trim();
  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    const msg =
      (detail as { msg?: unknown; message?: unknown }).msg ??
      (detail as { message?: unknown }).message;
    if (typeof msg === 'string' && msg.trim()) return msg.trim();
  }
  if (detail === undefined) {
    for (const value of [record.message, record.error]) {
      if (typeof value === 'string' && isPlainSentence(value)) return value.trim();
    }
  }
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) =>
        item && typeof item === 'object' && typeof (item as { msg?: unknown }).msg === 'string'
          ? (item as { msg: string }).msg
          : null
      )
      .filter((msg): msg is string => Boolean(msg));
    if (messages.length) return messages.join('; ');
  }
  return fallback;
}

/** The machine-readable half of an error: a code, and when to come back. */
export interface ErrorReason {
  code?: string;
  retryAfter?: number;
  /** The whole object, for a refusal that comes with a choice. */
  detail?: object;
}

/** The code and the wait an error object carries. */
export function reasonOf(value: unknown): ErrorReason {
  if (!value || typeof value !== 'object') return {};
  const { code, retry_after: retryAfter } = value as { code?: unknown; retry_after?: unknown };
  return {
    code: typeof code === 'string' && code ? code : undefined,
    retryAfter: typeof retryAfter === 'number' && retryAfter > 0 ? retryAfter : undefined,
    detail: value,
  };
}

/** The same, read from the body of a failed response (`{"detail": {...}}`). */
export function errorReason(body: string): ErrorReason {
  try {
    return reasonOf((JSON.parse(body) as { detail?: unknown } | null)?.detail);
  } catch {
    return {};
  }
}
