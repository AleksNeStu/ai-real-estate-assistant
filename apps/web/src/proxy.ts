import createMiddleware from 'next-intl/middleware';
import { NextRequest, NextResponse } from 'next/server';
import { extensions } from '@/extensions';
import { hasPage, ownPageAt } from '@/lib/distribution';
import { applyIndexingGuard } from '@/lib/indexing';
import { classifyRoute } from '@/lib/public-routes';
import { routing } from './i18n/routing';

const { locales: routingLocales, defaultLocale } = routing;

/**
 * Next.js Proxy for i18n routing and authentication protection.
 *
 * (Renamed from `middleware` to `proxy` per Next.js 16 — the `middleware`
 *  file convention is deprecated in v16.0.0.)
 *
 * This proxy:
 * 1. Handles locale detection and redirection
 * 2. Decides what a visitor without an account may reach
 *
 * The routes are classified in `src/lib/public-routes.ts`: the public ones,
 * the ones that belong to an account, and the sign-in itself. A route that
 * belongs to none of them is sent to the sign-in page.
 *
 * Not the proxy's business:
 * - /api/* - the API has its own authentication
 * - /_next/* - Next.js internals
 * - /static/* - Static files
 * - /favicon.ico - Favicon
 */

// Create the next-intl middleware
const intlMiddleware = createMiddleware(routing);

/**
 * What the i18n routing says to the page: the locale of the request and the cookie that keeps it.
 *
 * A response says either "go on" or "answer with another page", so the first is taken out.
 */
function requestHeadersOf(response: NextResponse): Headers {
  const headers = new Headers(response.headers);
  headers.delete('x-middleware-next');
  headers.delete('location');
  return headers;
}

/**
 * The request without the languages of the browser, for a site that names its own first one.
 *
 * A guess sends a crawler, which names none or English, to another page than the readers of
 * the site. The language a visitor chose is in a cookie and stays.
 */
function withoutGuess(request: NextRequest): NextRequest {
  if (!extensions.defaultLocale) return request;
  const headers = new Headers(request.headers);
  headers.delete('accept-language');
  return new NextRequest(request, { headers });
}

/** The path as the lists of routes write it: without the language. */
function pathWithoutLocaleOf(pathname: string): string {
  const [first, ...rest] = pathname.split('/').filter(Boolean);
  return routingLocales.some((locale) => locale === first) ? `/${rest.join('/')}` : pathname;
}

async function handleRequest(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Handle API routes separately (no i18n)
  if (pathname.startsWith('/api/')) {
    return NextResponse.next();
  }

  // Handle static files and Next.js internals
  if (
    pathname.startsWith('/_next/') ||
    pathname.startsWith('/static/') ||
    pathname === '/favicon.ico'
  ) {
    return NextResponse.next();
  }

  // First, handle i18n routing
  const intlResponse = intlMiddleware(withoutGuess(request));

  // Extract locale from pathname or use default
  const pathSegments = pathname.split('/').filter(Boolean);
  const localeFromPath = pathSegments[0];
  const hasLocalePrefix = routingLocales.includes(
    localeFromPath as (typeof routingLocales)[number]
  );
  const currentLocale = hasLocalePrefix ? localeFromPath : defaultLocale;

  // Get the path without locale prefix for route checking
  const pathWithoutLocale = pathWithoutLocaleOf(pathname);

  // No route matches this address, so the answer is a real 404.
  const nothingHere = () =>
    NextResponse.rewrite(new URL(`/${currentLocale}/not-here`, request.url), {
      headers: requestHeadersOf(intlResponse),
    });
  if (!hasPage(pathWithoutLocale)) return nothingHere();

  // A page of its own at an address of the application. Without a locale in the address the
  // visitor is first sent to the one with it.
  const ownPage = ownPageAt(pathWithoutLocale);
  if (ownPage && hasLocalePrefix) {
    const target = new URL(`/${currentLocale}${ownPage}`, request.url);
    target.search = request.nextUrl.search;
    return NextResponse.rewrite(target, { headers: requestHeadersOf(intlResponse) });
  }

  // The routes the visitor may reach without an account, the routes that
  // belong to an account, and the sign-in itself are one list in one place -
  // `src/lib/public-routes.ts` - so a test can read the same names the proxy
  // reads. A route that belongs to none of them is a route that needs an
  // account it should not need, and the test that reads the routes of the
  // tree fails when that happens.
  const routeClass = classifyRoute(pathWithoutLocale);

  if (routeClass !== 'unknown') {
    return intlResponse;
  }
  // A site of its own names all its pages. An address it does not name is a mistake in the
  // address, and a sign-in would not make a page of it.
  if (extensions.site) return nothingHere();

  // If the intl middleware returned a redirect (for locale handling), return it
  if (intlResponse.status === 307 || intlResponse.status === 308) {
    // But still check auth for the redirect destination
    const location = intlResponse.headers.get('location');
    if (location) {
      const redirectUrl = new URL(location);
      const redirectPath = redirectUrl.pathname;

      // Extract locale from redirect path
      const redirectSegments = redirectPath.split('/').filter(Boolean);
      const redirectLocale = redirectSegments[0];
      const redirectPathWithoutLocale = routingLocales.includes(
        redirectLocale as (typeof routingLocales)[number]
      )
        ? '/' + redirectSegments.slice(1).join('/')
        : redirectPath;

      // Check if redirecting to auth route
      if (redirectPathWithoutLocale.startsWith('/auth/') || redirectPathWithoutLocale === '/auth') {
        return intlResponse;
      }
    }
    // For non-auth redirects, continue with auth check
  }

  // Allow CI Lighthouse audits to bypass auth
  if (process.env.LHCI_AUTH_BYPASS === 'true') {
    return intlResponse;
  }

  // Demo mode: allow all routes without authentication
  if (process.env.NEXT_PUBLIC_DEMO_MODE === 'true') {
    return intlResponse;
  }

  // Check for access_token cookie (set by backend auth)
  const accessToken = request.cookies.get('access_token')?.value;

  if (!accessToken) {
    // No access token found, redirect to login with locale
    const loginUrl = new URL(`/${currentLocale}/auth/login`, request.url);
    loginUrl.searchParams.set('redirect', pathname);
    return NextResponse.redirect(loginUrl);
  }

  // Token exists, return the intl response (or continue)
  return intlResponse;
}

/**
 * Indexing guard.
 *
 * A deployment that is not ready to be published must be able to say so at
 * runtime, without a rebuild. See `src/lib/indexing.ts` for the rule.
 */
export async function proxy(request: NextRequest) {
  const response = await handleRequest(request);
  applyIndexingGuard(response.headers, pathWithoutLocaleOf(request.nextUrl.pathname));
  return response;
}

/**
 * Configure which routes the proxy should run on.
 *
 * Matches all request paths except:
 * - api routes (handled by backend)
 * - _next/static (static files)
 * - _next/image (image optimization files)
 * - favicon.ico (favicon file)
 * - static files
 */
export const config = {
  matcher: [
    /*
     * Match all request paths except:
     * - api routes that don't need proxy (handled by backend)
     * - _next/static (static files)
     * - _next/image (image optimization files)
     * - favicon.ico (favicon file)
     * - static files
     */
    '/((?!api/|_next/static|_next/image|favicon.ico|static|.*\\..*).*)',
  ],
};
