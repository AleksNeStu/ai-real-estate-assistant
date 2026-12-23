/// <reference lib="webworker" />

// Service Worker for PropVector AI PWA
// Provides offline caching, asset pre-caching, and network strategies

// A new number drops what the earlier worker kept, the answers of the API
// among it.
const CACHE_NAME = 'realestate-ai-v2';
const STATIC_CACHE = 'static-v2';

// The app shell to pre-cache on install.
//
// The shell is the landing page of the two maintained languages. The root of
// the site ('/') is a redirect into a language, and a redirect is not a
// document that can be cached - so the languages themselves are the shell,
// and the offline fallback has something real to serve.
const PRECACHE_URLS = [
  '/en',
  '/pl',
  '/manifest.json',
  '/icon-192x192.svg',
  '/icon-512x512.svg',
  '/icon-maskable.svg',
];

// Install event — pre-cache essential assets (fail soft per-URL so a
// single 404 doesn't break the whole install).
//
// The worker does NOT take over on install. A new version waits until the
// visitor accepts it — the page tells them there is one and the reload
// happens when they say so. An update that applied itself would replace the
// page under the reader.
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(STATIC_CACHE)
      .then(async (cache) => {
        await Promise.all(
          PRECACHE_URLS.map(async (url) => {
            try {
              const response = await fetch(url, { cache: 'no-cache' });
              if (response.ok) {
                await cache.put(url, response.clone());
              }
            } catch {
              // Network or fetch error for this URL - skip silently so
              // install still completes for the URLs that worked.
            }
          })
        );
      })
  );
});

// Activate event — clean up old caches
self.addEventListener('activate', (event) => {
  const allowedCaches = new Set([CACHE_NAME, STATIC_CACHE]);

  event.waitUntil(
    caches
      .keys()
      .then((cacheNames) => {
        return Promise.all(
          cacheNames.filter((name) => !allowedCaches.has(name)).map((name) => caches.delete(name))
        );
      })
      .then(() => {
        return self.clients.claim();
      })
  );
});

// Fetch event — pages and the files they are made of.
//
// Everything else goes to the network untouched:
// - another host (map tiles, photos, the measurement beacon): a request the
//   worker repeats is held to its own rules for connections, and was refused;
// - the API: an answer belongs to the account that asked for it, and a kept one
//   would be there for the next person at this browser;
// - the data of a page change inside the app: a made-up "offline" answer is not
//   what the router expects, and a failed request makes it load the page.
self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Skip non-GET requests
  if (request.method !== 'GET') return;

  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return;
  // A link somebody was sent. When it is taken back it has to stop working here too.
  if (/\/(shortlist|cma\/shared)\//.test(url.pathname)) return;

  // Route: Static assets → Cache First
  if (isStaticAsset(url.pathname)) {
    event.respondWith(cacheFirst(request, STATIC_CACHE));
    return;
  }

  // Route: Navigation requests → Network First with offline fallback
  if (request.mode === 'navigate') {
    event.respondWith(networkFirstWithOfflineFallback(request));
  }
});

/**
 * Cache First strategy — serve from cache, fallback to network
 * Best for static assets that rarely change (fonts, images, JS/CSS bundles)
 */
async function cacheFirst(request, cacheName) {
  const cached = await caches.match(request);
  if (cached) {
    return cached;
  }

  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(cacheName);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    return new Response('', { status: 408, statusText: 'Request timeout' });
  }
}

/**
 * Network First with offline fallback for navigation requests
 */
async function networkFirstWithOfflineFallback(request) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(CACHE_NAME);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    // The page the visitor was last on - the last state they saw.
    const cached = await caches.match(request);
    if (cached) {
      return cached;
    }
    // The shell of the app, when the visitor opens a page they have not seen
    // while the connection is gone.
    for (const url of ['/en', '/pl']) {
      const fallback = await caches.match(url);
      if (fallback) {
        return fallback;
      }
    }
    return new Response('You are offline', {
      status: 503,
      headers: { 'Content-Type': 'text/plain' },
    });
  }
}

/**
 * Check if a request path is a static asset
 */
function isStaticAsset(pathname) {
  return (
    pathname.startsWith('/_next/static/') ||
    pathname.startsWith('/fonts/') ||
    /\.(js|css|woff2?|ttf|eot|svg|png|jpg|jpeg|gif|ico|webp)$/i.test(pathname)
  );
}

// Handle messages from the main thread
//
// SKIP_WAITING is the visitor accepting the update: the waiting worker takes
// over and claims the open pages, and the page reloads onto it.
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
    self.clients.claim();
  }
});
