/** @jest-environment node */
import { pathToRegexp } from 'next/dist/compiled/path-to-regexp';

import { securityHeaders, type SecurityHeadersOptions } from '../security-headers';

/** The headers every page answers with, and the pages another site may show in a frame. */

const PRODUCTION: SecurityHeadersOptions = {
  production: true,
  forceHttps: true,
  siteOrigin: 'https://example.org',
  apiUrl: 'https://api.example.org/v1',
  privateRoutes: ['/settings', '/auth'],
};
const DEVELOPMENT = { ...PRODUCTION, production: false, forceHttps: false };

const POLICY =
  'geolocation=(), microphone=(), camera=(), payment=(), usb=(), magnetometer=(), gyroscope=()';
const NO_TOOLS = [{ key: 'Permissions-Policy', value: `${POLICY}, tools=()` }];
const rules = (csp: string, ...more: Array<{ key: string; value: string }>) => [
  {
    source: '/(.*)',
    headers: [
      { key: 'X-Content-Type-Options', value: 'nosniff' },
      { key: 'X-Frame-Options', value: 'DENY' },
      { key: 'X-XSS-Protection', value: '1; mode=block' },
      { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
      { key: 'Permissions-Policy', value: POLICY },
      { key: 'Content-Security-Policy', value: csp },
      ...more,
    ],
  },
  { source: '/:locale/settings/:path*', headers: NO_TOOLS },
  { source: '/:locale/auth/:path*', headers: NO_TOOLS },
];

describe('With no page to be framed', () => {
  // Every value here was read from the configuration before the list moved out of it.
  it('is the same list in production', () => {
    expect(securityHeaders(PRODUCTION)).toEqual(
      rules(
        "default-src 'self'; script-src 'self' 'unsafe-inline' https://static.cloudflareinsights.com https://challenges.cloudflare.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: https: blob:; font-src 'self' data:; connect-src 'self' https://api.example.org/v1 https://example.org https://fcm.googleapis.com https://updates.push.services.mozilla.com https://*.push.apple.com https://sentry.io https://*.ingest.sentry.io https://cloudflareinsights.com https://tiles.openfreemap.org; worker-src 'self' blob:; frame-src https://challenges.cloudflare.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests ",
        {
          key: 'Strict-Transport-Security',
          value: 'max-age=31536000; includeSubDomains; preload',
        }
      )
    );
  });

  it('is the same list in production over plain HTTP, with the API on the same origin', () => {
    expect(securityHeaders({ ...PRODUCTION, forceHttps: false, apiUrl: '/api/v1' })).toEqual(
      rules(
        "default-src 'self'; script-src 'self' 'unsafe-inline' https://static.cloudflareinsights.com https://challenges.cloudflare.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: https: blob:; font-src 'self' data:; connect-src 'self' https://example.org https://fcm.googleapis.com https://updates.push.services.mozilla.com https://*.push.apple.com https://sentry.io https://*.ingest.sentry.io https://cloudflareinsights.com https://tiles.openfreemap.org; worker-src 'self' blob:; frame-src https://challenges.cloudflare.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
      )
    );
  });

  it('is the same list in development', () => {
    expect(securityHeaders(DEVELOPMENT)).toEqual(
      rules(
        "default-src 'self'; script-src 'self' 'unsafe-eval' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https: blob: http://localhost:*; font-src 'self' data:; connect-src 'self' http://localhost:* ws://localhost:* https://localhost:* https://sentry.io https://*.ingest.sentry.io https://tiles.openfreemap.org; worker-src 'self' blob:; frame-src 'none'; object-src 'none'"
      )
    );
  });

  it('reads an empty list as none', () => {
    expect(securityHeaders({ ...PRODUCTION, framing: [] })).toEqual(securityHeaders(PRODUCTION));
  });
});

describe('With pages to be framed', () => {
  const framing = [
    { route: '/widget', origins: ['https://agency.example', 'https://*.partner.example:8443'] },
    { route: '/embed/map', origins: ['*'] },
  ];
  /** What a page answers with: the rules in their order, a later one over an earlier one. */
  const answer = (path: string, options = PRODUCTION) => {
    const headers: Record<string, string> = {};
    for (const rule of securityHeaders({ ...options, framing })) {
      if (!pathToRegexp(rule.source, [], { strict: true, sensitive: false }).test(path)) continue;
      for (const { key, value } of rule.headers) headers[key] = value;
    }
    return headers;
  };
  const ancestors = (path: string, options = PRODUCTION) =>
    answer(path, options)['Content-Security-Policy']?.match(/frame-ancestors ([^;]*)/)?.[1];

  it.each(['/widget', '/en/widget', '/pl/widget/42', '/widget/a/b'])(
    'lets %s be framed',
    (path) => {
      expect(answer(path)).not.toHaveProperty('X-Frame-Options');
      expect(ancestors(path)).toBe('https://agency.example https://*.partner.example:8443');
    }
  );

  it('gives each page its own origins', () => {
    expect(ancestors('/en/embed/map')).toBe('*');
    expect(answer('/en/embed/map')).not.toHaveProperty('X-Frame-Options');
  });

  it.each([
    '/',
    '/en',
    '/en/search',
    '/widget-other',
    '/en/widget-other',
    '/en/widgets',
    '/en/property/widget',
    '/en/embed',
    '/en/embed/maps',
    '/xx/widget',
  ])('keeps %s out of a frame', (path) => {
    expect(answer(path)['X-Frame-Options']).toBe('DENY');
    expect(ancestors(path)).toBe("'none'");
  });

  it('changes nothing else on a framed page', () => {
    const { 'X-Frame-Options': _frame, ...plain } = answer('/en');
    const framed = answer('/en/embed/map');

    expect({
      ...framed,
      'Content-Security-Policy': framed['Content-Security-Policy'].replace(
        'frame-ancestors *',
        "frame-ancestors 'none'"
      ),
    }).toEqual(plain);
  });

  it('names the origins in development too, where the policy is shorter', () => {
    expect(ancestors('/en/widget', DEVELOPMENT)).toContain('https://agency.example');
    expect(answer('/en/widget', DEVELOPMENT)).not.toHaveProperty('X-Frame-Options');
    expect(answer('/en', DEVELOPMENT)['X-Frame-Options']).toBe('DENY');
  });

  it('still offers an agent no tools on a private page that is framed', () => {
    const [, , ...rest] = securityHeaders({
      ...PRODUCTION,
      framing: [{ route: '/settings', origins: ['*'] }],
    });

    expect(rest).toEqual([
      { source: '/:locale/settings/:path*', headers: NO_TOOLS },
      { source: '/:locale/auth/:path*', headers: NO_TOOLS },
    ]);
  });
});

describe('A framing that cannot be right', () => {
  const build = (route: string, origins: string[]) => () =>
    securityHeaders({ ...PRODUCTION, framing: [{ route, origins }] });

  it.each([
    '',
    '/',
    'widget',
    '/widget/',
    '//widget',
    '/:path*',
    '/(.*)',
    '/wid get',
    '/en',
    '/pl/widget',
  ])('refuses the route "%s"', (route) => {
    expect(build(route, ['*'])).toThrow(`framing: "${route}"`);
  });

  it('refuses a route with nobody to show it', () => {
    expect(build('/widget', [])).toThrow('framing: "/widget" names no origin');
  });

  it.each([
    '',
    'agency.example',
    'https://',
    'https://agency.example/',
    'https://agency.example/page',
    'https://agency.example https://other.example',
    "https://agency.example; script-src 'unsafe-eval'",
    'https://agency.example\nX-Other: 1',
    'https://agency.example\n',
    "'self'",
    'https:',
    'https://*',
  ])('refuses the origin "%s"', (origin) => {
    expect(build('/widget', ['https://agency.example', origin])).toThrow('is not an origin');
  });

  it.each(['*', 'https://agency.example', 'http://localhost:3000', 'https://*.agency.example'])(
    'takes the origin "%s"',
    (origin) => {
      expect(build('/widget', [origin])).not.toThrow();
    }
  );
});

describe('Other origins a page may call', () => {
  const policy = (options: SecurityHeadersOptions) =>
    securityHeaders(options)[0].headers.find((h) => h.key === 'Content-Security-Policy')?.value;
  const calls = (options: SecurityHeadersOptions) =>
    policy(options)
      ?.split('; ')
      .find((directive) => directive.startsWith('connect-src '));

  it.each([
    ['production', PRODUCTION],
    ['development', DEVELOPMENT],
  ])('are named in connect-src in %s, and nowhere else', (_, options) => {
    const withOne = { ...options, connect: ['https://events.example.com'] };

    expect(calls(withOne)).toBe(`${calls(options)} https://events.example.com`);
    expect(policy(withOne)?.split('https://events.example.com')).toHaveLength(2);
  });

  it.each(['*', "'self'", 'events.example.com', 'https://events.example.com; script-src *'])(
    'stops the build for "%s"',
    (origin) => {
      expect(() => securityHeaders({ ...PRODUCTION, connect: [origin] })).toThrow(
        'is not an origin'
      );
    }
  );
});
