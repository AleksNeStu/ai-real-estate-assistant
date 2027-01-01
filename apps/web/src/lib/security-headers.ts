import type { NextConfig } from 'next';

import { locales } from '../i18n/config';
import type { Framing } from './extensions';

type HeaderRules = Awaited<ReturnType<NonNullable<NextConfig['headers']>>>;

export interface SecurityHeadersOptions {
  production: boolean;
  /** Whether the deployment is served over HTTPS. */
  forceHttps: boolean;
  /** The canonical origin of the site. */
  siteOrigin: string;
  /** Where the browser finds the API: a path, or an absolute URL. */
  apiUrl?: string;
  /** Pages that offer an agent no tools. */
  privateRoutes: readonly string[];
  /** Pages another site may show in a frame. */
  framing?: readonly Framing[];
  /** Other origins a page may send requests to. */
  connect?: readonly string[];
}

/** What no page of the site may use. `tools` is added per route below. */
const PERMISSIONS_POLICY =
  'geolocation=(), microphone=(), camera=(), payment=(), usb=(), magnetometer=(), gyroscope=()';

/** Written plainly: a pattern here would let more pages be framed than its reader sees. */
const ROUTE = /^(?:\/[\w-]+)+$/;
/** `scheme://host[:port]`. A space or a semicolon would write a policy of its own. */
const ORIGIN = /^[a-z][a-z\d+.-]*:\/\/(?:\*\.)?[a-z\d-]+(?:\.[a-z\d-]+)*(?::\d+)?$/i;

/** Stops the build when a page would be framed by somebody nobody meant. */
function checkFraming(framing: readonly Framing[]): void {
  for (const { route, origins } of framing) {
    const [, first] = route.split('/');
    if (!ROUTE.test(route) || (locales as readonly string[]).includes(first)) {
      throw new Error(
        `framing: "${route}" is not a page. Write its path without the locale, such as "/widget".`
      );
    }
    if (!origins.length) {
      throw new Error(`framing: "${route}" names no origin that may show it.`);
    }
    for (const origin of origins) {
      if (origin !== '*' && !ORIGIN.test(origin)) {
        throw new Error(
          `framing: "${origin}" of "${route}" is not an origin. Write "https://example.com" or "*".`
        );
      }
    }
  }
}

/** Stops the build when a page would be allowed to call somebody nobody meant. */
function checkConnect(connect: readonly string[]): void {
  for (const origin of connect) {
    if (!ORIGIN.test(origin)) {
      throw new Error(`connect: "${origin}" is not an origin. Write "https://api.example.com".`);
    }
  }
}

/** The security headers of every page, as `next.config.ts` hands them to Next.js. */
export function securityHeaders({
  production,
  forceHttps,
  siteOrigin,
  apiUrl,
  privateRoutes,
  framing = [],
  connect = [],
}: SecurityHeadersOptions): HeaderRules {
  checkFraming(framing);
  checkConnect(connect);

  // Content Security Policy
  // Development: More permissive for hot reload and inline scripts
  // Production: Strict policy allowing only trusted sources
  const cspDirectives = production
    ? {
        'default-src': ["'self'"],
        'script-src': [
          "'self'",
          "'unsafe-inline'",
          // The measurement beacon (Cloudflare Web Analytics). It is
          // cookieless and third-party requests are otherwise not allowed.
          'https://static.cloudflareinsights.com',
          // The optional challenge on the forms that send a letter.
          'https://challenges.cloudflare.com',
        ],
        'style-src': ["'self'", "'unsafe-inline'"],
        'img-src': ["'self'", 'data:', 'https:', 'blob:'],
        'font-src': ["'self'", 'data:'],
        'connect-src': [
          "'self'",
          ...(apiUrl?.startsWith('http') ? [apiUrl] : []),
          // The browser talks to the API on the same origin through the Next
          // proxy (`NEXT_PUBLIC_API_URL=/api/v1`), so `'self'` already covers
          // it. The extra origin is the canonical host, for the case where the
          // API URL is configured as an absolute URL.
          siteOrigin,
          // Push notification services
          'https://fcm.googleapis.com',
          'https://updates.push.services.mozilla.com',
          'https://*.push.apple.com',
          // Sentry error tracking
          'https://sentry.io',
          'https://*.ingest.sentry.io',
          // The measurement beacon reports to Cloudflare.
          'https://cloudflareinsights.com',
          // The default vector map (OpenFreeMap): style, tiles, glyphs.
          'https://tiles.openfreemap.org',
          ...connect,
        ],
        // MapLibre runs its tile worker from a blob URL.
        'worker-src': ["'self'", 'blob:'],
        'frame-src': ['https://challenges.cloudflare.com'],
        'object-src': ["'none'"],
        'base-uri': ["'self'"],
        'form-action': ["'self'"],
        'frame-ancestors': ["'none'"],
        ...(forceHttps ? { 'upgrade-insecure-requests': [] } : {}),
      }
    : {
        'default-src': ["'self'"],
        'script-src': ["'self'", "'unsafe-eval'", "'unsafe-inline'"],
        'style-src': ["'self'", "'unsafe-inline'"],
        'img-src': ["'self'", 'data:', 'https:', 'blob:', 'http://localhost:*'],
        'font-src': ["'self'", 'data:'],
        'connect-src': [
          "'self'",
          'http://localhost:*',
          'ws://localhost:*',
          'https://localhost:*',
          // Sentry error tracking (development)
          'https://sentry.io',
          'https://*.ingest.sentry.io',
          // The default vector map (OpenFreeMap): style, tiles, glyphs.
          'https://tiles.openfreemap.org',
          ...connect,
        ],
        // MapLibre runs its tile worker from a blob URL.
        'worker-src': ["'self'", 'blob:'],
        'frame-src': ["'none'"],
        'object-src': ["'none'"],
      };

  /** The headers of a page. Without origins no other site may show it in a frame. */
  const pageHeaders = (origins?: readonly string[]) => [
    {
      key: 'X-Content-Type-Options',
      value: 'nosniff',
    },
    // It cannot name an origin, so a framed page goes without it.
    ...(origins
      ? []
      : [
          {
            key: 'X-Frame-Options',
            value: 'DENY',
          },
        ]),
    {
      key: 'X-XSS-Protection',
      value: '1; mode=block',
    },
    {
      key: 'Referrer-Policy',
      value: 'strict-origin-when-cross-origin',
    },
    {
      key: 'Permissions-Policy',
      // `tools` (WebMCP) is not named: its default is this origin, and a
      // browser outside the trial warns about a name it does not know.
      value: PERMISSIONS_POLICY,
    },
    {
      key: 'Content-Security-Policy',
      value: Object.entries({
        ...cspDirectives,
        ...(origins ? { 'frame-ancestors': origins } : {}),
      })
        .map(([directive, values]) => `${directive} ${values.join(' ')}`)
        .join('; '),
    },
    // HSTS only in production when using HTTPS
    ...(forceHttps
      ? [
          {
            key: 'Strict-Transport-Security',
            value: 'max-age=31536000; includeSubDomains; preload',
          },
        ]
      : []),
  ];

  // A later rule can replace a header and cannot remove one, so the rule for
  // every page steps around the framed ones.
  const anyLocale = locales.join('|');
  const framed = framing.map(({ route }) => route.slice(1)).join('|');

  return [
    {
      source: framed ? `/((?!(?:(?:${anyLocale})/)?(?:${framed})(?:/|$)).*)` : '/(.*)',
      headers: pageHeaders(),
    },
    ...framing.map(({ route, origins }) => ({
      source: `/:locale(${anyLocale})?${route}/:path*`,
      headers: pageHeaders(origins),
    })),
    // The account, the sign-in and the administration offer an agent no
    // tools (WebMCP). A later rule with the same header name wins.
    ...privateRoutes.map((route) => ({
      source: `/:locale${route}/:path*`,
      headers: [{ key: 'Permissions-Policy', value: `${PERMISSIONS_POLICY}, tools=()` }],
    })),
  ];
}
