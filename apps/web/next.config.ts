import type { NextConfig } from 'next';
import { dirname, resolve } from 'path';
import { fileURLToPath } from 'url';
import createNextIntlPlugin from 'next-intl/plugin';
import withPWAInit from '@ducanh2912/next-pwa';
import { withSentryConfig } from '@sentry/nextjs';

import { ACCOUNT_ROUTES, AUTH_ROUTES } from './src/lib/public-routes';

const configDir = dirname(fileURLToPath(import.meta.url));
const turbopackRoot = resolve(configDir, '..', '..');

// The canonical site origin, read the same way `src/lib/site.ts` reads it:
// the build argument, with the public demo address as the fallback. The CSP
// needs the origin at config load time, before any module of the app runs.
function canonicalOrigin(): string {
  const configured = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  try {
    return new URL(configured || 'https://demo.propvectorai.com').origin;
  } catch {
    return 'https://demo.propvectorai.com';
  }
}

/** What no page of the site may use. `tools` is added per route below. */
const PERMISSIONS_POLICY =
  'geolocation=(), microphone=(), camera=(), payment=(), usb=(), magnetometer=(), gyroscope=()';

const PRIVATE_ROUTES = [...ACCOUNT_ROUTES, ...AUTH_ROUTES];

const withNextIntl = createNextIntlPlugin('./src/i18n/request.ts');

// PWA configuration.
//
// The application ships its own service worker (`public/sw.js`): the app
// shell is precached for an offline start, and a new version waits until the
// visitor accepts it instead of replacing the page under them.
//
// `next-pwa` is disabled on purpose. It would write a workbox worker over
// that file, and a workbox worker takes over on its own - the update the
// task asks to be offered would be applied silently. It never wrote a worker
// here anyway: the build runs on Turbopack, where the plugin's webpack hooks
// do not run. The plugin is left in place so the reason is on the record.
const withPWA = withPWAInit({
  dest: 'public',
  disable: true,
});

const nextConfig: NextConfig = {
  output: 'standalone',
  turbopack: {
    root: turbopackRoot,
  },
  images: {
    formats: ['image/avif', 'image/webp'],
    deviceSizes: [640, 828, 1080, 1200, 1920],
  },
  experimental: {
    optimizePackageImports: ['recharts', 'lucide-react', 'date-fns'],
  },
  async headers() {
    const isProduction = process.env.NODE_ENV === 'production';

    // `upgrade-insecure-requests` and HSTS only make sense on a deployment
    // that is served over HTTPS: on a plain-HTTP deployment the browser
    // upgrades every request to HTTPS, the connection fails, and the page
    // loses its assets. The e2e stack is served over HTTP, so the switch is
    // explicit - the default keeps the production behaviour.
    const forceHttps = isProduction && process.env.FORCE_HTTPS !== 'false';

    // Content Security Policy
    // Development: More permissive for hot reload and inline scripts
    // Production: Strict policy allowing only trusted sources
    const cspDirectives = isProduction
      ? {
          'default-src': ["'self'"],
          'script-src': [
            "'self'",
            "'unsafe-inline'",
            // The measurement beacon (Cloudflare Web Analytics). It is
            // cookieless and third-party requests are otherwise not allowed.
            'https://static.cloudflareinsights.com',
          ],
          'style-src': ["'self'", "'unsafe-inline'"],
          'img-src': ["'self'", 'data:', 'https:', 'blob:'],
          'font-src': ["'self'", 'data:'],
          'connect-src': [
            "'self'",
            ...(process.env.NEXT_PUBLIC_API_URL?.startsWith('http')
              ? [process.env.NEXT_PUBLIC_API_URL]
              : []),
            // The browser talks to the API on the same origin through the Next
            // proxy (`NEXT_PUBLIC_API_URL=/api/v1`), so `'self'` already covers
            // it. The extra origin is the canonical host, for the case where the
            // API URL is configured as an absolute URL.
            canonicalOrigin(),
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
          ],
          // MapLibre runs its tile worker from a blob URL.
          'worker-src': ["'self'", 'blob:'],
          'frame-src': ["'none'"],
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
          ],
          // MapLibre runs its tile worker from a blob URL.
          'worker-src': ["'self'", 'blob:'],
          'frame-src': ["'none'"],
          'object-src': ["'none'"],
        };

    const cspHeaderValue = Object.entries(cspDirectives)
      .map(([directive, values]) => `${directive} ${values.join(' ')}`)
      .join('; ');

    return [
      {
        source: '/(.*)',
        headers: [
          {
            key: 'X-Content-Type-Options',
            value: 'nosniff',
          },
          {
            key: 'X-Frame-Options',
            value: 'DENY',
          },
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
            value: cspHeaderValue,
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
        ],
      },
      // The account, the sign-in and the administration offer an agent no
      // tools (WebMCP). A later rule with the same header name wins.
      ...PRIVATE_ROUTES.map((route) => ({
        source: `/:locale${route}/:path*`,
        headers: [{ key: 'Permissions-Policy', value: `${PERMISSIONS_POLICY}, tools=()` }],
      })),
    ];
  },
};

// Sentry configuration wrapper - only wrap when auth token is available
const sentryBuildOptions = {
  silent: true,
  org: process.env.SENTRY_ORG,
  project: process.env.SENTRY_PROJECT,
};

export default process.env.SENTRY_AUTH_TOKEN
  ? withSentryConfig(withPWA(withNextIntl(nextConfig)), sentryBuildOptions)
  : withPWA(withNextIntl(nextConfig));
