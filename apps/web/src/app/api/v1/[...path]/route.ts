import type { NextRequest } from 'next/server';

export const runtime = 'nodejs';

type ProxyContext = {
  params: Promise<{
    path: string[];
  }>;
};

const HOP_BY_HOP_RESPONSE_HEADERS = new Set<string>([
  'connection',
  'keep-alive',
  'proxy-authenticate',
  'proxy-authorization',
  'te',
  'trailer',
  'transfer-encoding',
  'upgrade',
]);

const FORWARDED_REQUEST_HEADERS = [
  'accept',
  'accept-language',
  'authorization',
  'content-type',
  'cookie',
  'user-agent',
  // `x-user-email` is deliberately NOT here. A browser could put any
  // address in it, so it was an assertion, not an identity: the backend
  // resolves the account behind the session token instead. Forwarding it
  // would let a caller put a name on the request; not forwarding it means
  // the name never reaches the backend at all.
  'x-request-id',
  // The double-submit half of the CSRF protection: the backend compares
  // this header with the csrf_token cookie, and both have to reach it.
  'x-csrf-token',
  // The solved challenge of a form that sends a letter.
  'cf-turnstile-response',
  // A visitor's own provider key and the provider it belongs to. The backend
  // answers on that account and keeps neither.
  'x-model-key',
  'x-model-provider',
  // CORS. Without `origin` the backend cannot tell that the request comes
  // from a browser on another host, and it drops the allow-origin header; a
  // preflight also loses the method and header it is asking about, so the
  // backend answers 405 instead of the preflight response.
  'origin',
  'access-control-request-method',
  'access-control-request-headers',
] as const;

// The address of the visitor, as the edge that fronts this deployment
// sees it - in the order the backend trusts (`apps/api/utils/free_tier.py`).
//
// 1. `cf-connecting-ip`: Cloudflare writes it on the request it forwards,
//    and a browser cannot override it.
// 2. The RIGHT-MOST `x-forwarded-for` hop: the one the last proxy in front
//    of the app appended. The first entry is whatever the browser sent, so
//    trusting it let any caller pick the address a rate limit counts.
// 3. The socket peer: a Next.js route handler is not given it, so there is
//    no third source here and the address is left unset.
//
// `x-real-ip` is not read: on a deployment without a proxy that sets it, it
// is a header the browser writes.
function resolveVisitorAddress(original: Headers): string | undefined {
  const connectingIp = original.get('cf-connecting-ip')?.trim();
  if (connectingIp) return connectingIp;

  const hops = (original.get('x-forwarded-for') ?? '')
    .split(',')
    .map((hop) => hop.trim())
    .filter(Boolean);
  return hops.length ? hops[hops.length - 1] : undefined;
}

function isProductionRuntime(): boolean {
  if (process.env.NODE_ENV === 'production') return true;
  if (process.env.VERCEL_ENV === 'production') return true;
  if (process.env.VERCEL === '1') return true;
  return false;
}

function isLocalhostUrl(value: string): boolean {
  const trimmed = value.trim().toLowerCase();
  return (
    trimmed.includes('://localhost') ||
    trimmed.includes('://127.0.0.1') ||
    trimmed.includes('://[::1]') ||
    trimmed.includes('://0.0.0.0')
  );
}

function getBackendApiBaseUrl(): string {
  const raw = process.env.BACKEND_API_URL;
  if (isProductionRuntime()) {
    const trimmed = raw?.trim();
    if (!trimmed) {
      throw new Error('BACKEND_API_URL must be set in production');
    }
    if (isLocalhostUrl(trimmed)) {
      throw new Error('BACKEND_API_URL must not point to localhost in production');
    }
  }

  // Use BACKEND_API_URL env var with dynamic port support
  const defaultBackendUrl =
    process.env.BACKEND_API_URL ||
    (process.env.BACKEND_PORT
      ? `http://localhost:${process.env.BACKEND_PORT}/api/v1`
      : 'http://localhost:8000/api/v1');
  const fallback = raw || defaultBackendUrl;
  return fallback.replace(/\/+$/, '');
}

function getApiAccessKey(): string | undefined {
  const raw = process.env.API_ACCESS_KEY;
  if (raw) {
    const trimmed = raw.trim();
    if (trimmed) return trimmed;
  }

  const rotated = process.env.API_ACCESS_KEYS;
  if (!rotated) return undefined;
  const first = rotated
    .split(',')
    .map((value) => value.trim())
    .find((value) => Boolean(value));
  return first ? first : undefined;
}

function buildBackendUrl(requestUrl: URL, pathParts: string[]): string {
  const base = getBackendApiBaseUrl();
  const encodedPath = pathParts.map((part) => encodeURIComponent(part)).join('/');
  const joined = encodedPath ? `${base}/${encodedPath}` : base;
  const target = new URL(joined);
  target.search = requestUrl.search;
  return target.toString();
}

function buildBackendRequestHeaders(original: Headers): Headers {
  const headers = new Headers();

  for (const headerName of FORWARDED_REQUEST_HEADERS) {
    const value = original.get(headerName);
    if (value) headers.set(headerName, value);
  }

  // The address of the visitor, re-expressed under the headers the backend
  // reads. Both are written here from the resolved address only: the
  // browser's own `x-forwarded-for` / `x-real-ip` never pass through as sent.
  //
  // `cf-connecting-ip` is deliberately NOT forwarded. It is the marker
  // Cloudflare writes on a request it forwards to an origin, and Cloudflare
  // refuses such a request when the destination hostname is itself behind
  // Cloudflare: the edge answers 403 with error 1000 ("DNS points to
  // prohibited IP"). Both the staging frontend and the staging backend are
  // fronted by Cloudflare, so forwarding it made every staging API call
  // fail. The address itself still has to reach the backend — without it the
  // backend sees the proxy's own address and counts every visitor of a
  // public deployment as one caller, which is a rate limit that then
  // throttles the whole site after one visitor's worth of requests.
  const visitorAddress = resolveVisitorAddress(original);
  if (visitorAddress) {
    headers.set('x-real-ip', visitorAddress);
    headers.set('x-forwarded-for', visitorAddress);
  }

  const apiKey = getApiAccessKey();
  if (apiKey) headers.set('X-API-Key', apiKey);

  // The marker that says "this request came through the page". The proxy
  // lends the deployment's API key to every request it forwards, so the
  // backend cannot treat that key as a credential the caller holds: the
  // marker tells it that the key belongs to the deployment, not to the
  // visitor. The header is not in the forwarded list above, so a browser
  // cannot put one there - only this function sets it.
  headers.set('X-Aire-Proxy', 'web-frontend');

  // Prevent backend gzip compression — the proxy streams raw bytes to the
  // browser, so decompressing gzip in the browser would require forwarding
  // the Content-Encoding header. Requesting identity avoids the issue.
  headers.set('Accept-Encoding', 'identity');

  return headers;
}

async function proxyRequest(request: Request, context: ProxyContext): Promise<Response> {
  const requestUrl = new URL(request.url);
  const { path } = await context.params;
  const pathParts = path ?? [];

  const body = request.method === 'GET' || request.method === 'HEAD' ? undefined : request.body;

  const init: RequestInit & { duplex?: 'half' } = {
    method: request.method,
    headers: buildBackendRequestHeaders(request.headers),
    body,
    redirect: 'manual',
  };
  if (body) init.duplex = 'half';

  let backendUrl: string;
  try {
    backendUrl = buildBackendUrl(requestUrl, pathParts);
  } catch (error) {
    const message =
      error instanceof Error && error.message.trim()
        ? error.message.trim()
        : 'Proxy configuration error';
    return new Response(JSON.stringify({ detail: message }), {
      status: 500,
      headers: {
        'Content-Type': 'application/json',
        'Cache-Control': 'no-store',
      },
    });
  }

  // No limit here: the answer of the assistant is a stream that may write for
  // minutes, and the API sets the limits of its own work.
  // outbound-timeout: a streamed answer of our own API, which limits its work itself.
  const backendResponse = await fetch(backendUrl, init);

  const responseHeaders = new Headers();
  for (const [name, value] of backendResponse.headers.entries()) {
    if (HOP_BY_HOP_RESPONSE_HEADERS.has(name.toLowerCase())) continue;
    // `set-cookie` is handled separately below: `entries()` folds repeated
    // Set-Cookie headers into one comma-joined value, which browsers then
    // parse as a single (broken) cookie.
    if (name.toLowerCase() === 'set-cookie') continue;
    responseHeaders.set(name, value);
  }

  // Forward every Set-Cookie the backend issued (session/access_token cookies)
  // as a distinct header, so a logged-in browser keeps its session.
  const setCookies =
    typeof backendResponse.headers.getSetCookie === 'function'
      ? backendResponse.headers.getSetCookie()
      : [];
  if (setCookies.length > 0) {
    for (const cookie of setCookies) {
      responseHeaders.append('set-cookie', cookie);
    }
  } else {
    // Fallback for runtimes without `getSetCookie()`: keep the combined value.
    const combined = backendResponse.headers.get('set-cookie');
    if (combined) {
      responseHeaders.set('set-cookie', combined);
    }
  }

  return new Response(backendResponse.body, {
    status: backendResponse.status,
    statusText: backendResponse.statusText,
    headers: responseHeaders,
  });
}

export async function GET(request: NextRequest, context: ProxyContext): Promise<Response> {
  return proxyRequest(request, context);
}

export async function POST(request: NextRequest, context: ProxyContext): Promise<Response> {
  return proxyRequest(request, context);
}

export async function PUT(request: NextRequest, context: ProxyContext): Promise<Response> {
  return proxyRequest(request, context);
}

export async function PATCH(request: NextRequest, context: ProxyContext): Promise<Response> {
  return proxyRequest(request, context);
}

export async function DELETE(request: NextRequest, context: ProxyContext): Promise<Response> {
  return proxyRequest(request, context);
}

export async function OPTIONS(request: NextRequest, context: ProxyContext): Promise<Response> {
  return proxyRequest(request, context);
}
