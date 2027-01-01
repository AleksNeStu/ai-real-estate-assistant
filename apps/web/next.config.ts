import type { NextConfig } from 'next';
import { dirname, resolve } from 'path';
import { fileURLToPath } from 'url';
import createNextIntlPlugin from 'next-intl/plugin';
import withPWAInit from '@ducanh2912/next-pwa';
import { withSentryConfig } from '@sentry/nextjs';

import { extensions } from './src/extensions';
import { ACCOUNT_ROUTES, AUTH_ROUTES } from './src/lib/public-routes';
import { securityHeaders } from './src/lib/security-headers';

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
  // The title, the description and the canonical stand in the head for every reader. Next.js
  // sends them after the page and has the browser move them, except to the bots it knows; the
  // crawlers of ChatGPT, Claude and Perplexity run no script and are not among those. The
  // pages wait for the same data anyway.
  htmlLimitedBots: /.*/,
  output: 'standalone',
  // A tab older than the last release loads the page anew on its next
  // navigation instead of asking for files that are gone.
  ...(process.env.DEPLOYMENT_ID ? { deploymentId: process.env.DEPLOYMENT_ID } : {}),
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

    return securityHeaders({
      production: isProduction,
      forceHttps,
      siteOrigin: canonicalOrigin(),
      apiUrl: process.env.NEXT_PUBLIC_API_URL,
      privateRoutes: PRIVATE_ROUTES,
      framing: extensions.framing,
      connect: extensions.connect,
    });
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
