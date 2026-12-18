/**
 * The map of the search page, and its tiles.
 *
 * The rest of the suite mocks the API, and the landing map's suite proves
 * that the pins draw. Neither proves that the search page's map asks for its
 * tiles at all - and a map that asks for nothing is an empty rectangle that
 * looks like a broken page.
 *
 * The tiles are the free ones: the default MapLibre map fetches vector tiles
 * from OpenFreeMap, and the opt-in Leaflet fallback asks THIS origin for an
 * OpenStreetMap tile through `/api/tiles`. Either way the map needs no key.
 * The suite records what the map asked for so it separates the two failures:
 *
 *   - the map did not ask for tiles          -> the product is broken
 *   - the map asked and the host refused     -> the network is broken, and the
 *                                              suite says so instead of
 *                                              turning a third party's outage
 *                                              into a red gate
 *
 * Run with:
 *   E2E_STACK=true STACK_BACKEND_URL=... STACK_FRONTEND_URL=... \
 *   PLAYWRIGHT_START_WEB=false npx playwright test e2e/infrastructure
 */

import { test, expect, type Page } from '@playwright/test';

/**
 * The map frame of the page. The streamed page can carry the frame twice for
 * a moment while it hydrates, so the locator resolves to the first one.
 */
function mapLocator(page: Page) {
  return page.locator('[role="application"]').first();
}

const BACKEND_URL = process.env.STACK_BACKEND_URL || 'http://localhost:8082';
const FRONTEND_URL = process.env.STACK_FRONTEND_URL || 'http://localhost:3082';
const API_ACCESS_KEY = process.env.API_ACCESS_KEY || '';

test.skip(process.env.E2E_STACK !== 'true', 'needs the Docker Compose stack (E2E_STACK=true)');

/** The route the browser asks for a tile from the Leaflet fallback. */
const TILE_ROUTE = /\/api\/tiles\/\d+\/\d+\/\d+/;
/** The OpenFreeMap tile endpoints the default MapLibre map asks for. */
const OPENFREEMAP_TILE_ROUTE = /tiles\.openfreemap\.org\/(?:planet|natural_earth)\//;

function apiHeaders(): Record<string, string> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (API_ACCESS_KEY) {
    headers['X-API-Key'] = API_ACCESS_KEY;
  }
  return headers;
}

test.describe('The map of the search page', () => {
  // One visitor at a time: the demo catalogue fills up in the background, and
  // the map is the same page for everyone.
  test.describe.configure({ mode: 'serial' });

  // The catalogue is seeded when the backend starts, and the seeding embeds
  // every listing - a minute or two of work on a CI runner.
  test.setTimeout(300_000);

  test('the demo catalogue fills up, so the map has listings to draw', async ({ request }) => {
    const deadline = Date.now() + 240_000;

    while (Date.now() < deadline) {
      const response = await request.post(`${BACKEND_URL}/api/v1/search`, {
        headers: apiHeaders(),
        data: { query: 'apartment in Krakow' },
        timeout: 60_000,
      });

      if (response.ok()) {
        const body = (await response.json()) as { results?: unknown[] };
        if ((body.results ?? []).length > 0) {
          return;
        }
      }

      await new Promise((resolve) => setTimeout(resolve, 5000));
    }

    throw new Error('the demo catalogue never filled up');
  });

  test('the map asks for its tiles, and the tiles arrive', async ({ page }) => {
    const requested: string[] = [];
    const failed: string[] = [];
    const fallbacks: string[] = [];

    const track = (url: string) =>
      TILE_ROUTE.test(url) || OPENFREEMAP_TILE_ROUTE.test(url);
    page.on('request', (request) => {
      if (track(request.url())) requested.push(request.url());
    });
    page.on('requestfailed', (request) => {
      if (track(request.url())) failed.push(request.url());
    });
    page.on('response', (response) => {
      if (!TILE_ROUTE.test(response.url())) return;
      // The route answers with the transparent tile and says so in the
      // header when the tile host did not answer.
      if (response.headers()['x-tile-cache'] === 'FALLBACK') fallbacks.push(response.url());
    });

    await page.goto(`${FRONTEND_URL}/search?q=apartment%20in%20Krakow`);

    // The map itself: the page opens on it. The map component loads on demand
    // and its results arrive after the search call, so wait for the surface
    // itself (a MapLibre canvas or a Leaflet tile) before deciding which
    // provider drew it.
    const canvas = page.locator('.maplibregl-canvas');
    const tiles = page.locator('.leaflet-tile');
    await expect
      .poll(async () => (await canvas.count()) + (await tiles.count()), { timeout: 60_000 })
      .toBeGreaterThan(0);

    if ((await canvas.count()) > 0) {
      // MapLibre draws into a canvas; the vector tiles are what it paints.
      await expect(canvas.first()).toBeVisible({ timeout: 60_000 });
      await expect(mapLocator(page)).toBeVisible({ timeout: 60_000 });
      await expect
        .poll(async () => requested.length, { timeout: 60_000 })
        .toBeGreaterThan(0);
      expect(failed.length, `the tile host failed outright: ${failed.join(', ')}`).toBe(0);
      return;
    }

    // The opt-in Leaflet fallback asks this origin for raster tiles. Leaflet
    // puts one <img> per tile in the tile pane, and a tile that arrived has a
    // natural size; a tile that did not has none.
    await expect(mapLocator(page)).toBeVisible({ timeout: 60_000 });
    await expect(tiles.first()).toBeVisible({ timeout: 60_000 });

    const deadline = Date.now() + 60_000;
    let painted = 0;
    let total = 0;
    while (Date.now() < deadline) {
      const state = await page.evaluate(() => {
        const images = Array.from(document.querySelectorAll('.leaflet-tile'));
        return {
          total: images.length,
          painted: images.filter((image) => (image as HTMLImageElement).naturalWidth > 0).length,
        };
      });
      total = state.total;
      painted = state.painted;
      if (total > 0 && painted === total) break;
      await page.waitForTimeout(500);
    }

    // The map asked for tiles. If it never asked, the map is broken - that is
    // the product's fault, and it fails here.
    expect(
      requested.length,
      'the map asked for no tiles at all, so it drew no map'
    ).toBeGreaterThan(0);

    // The tile route is ours. If it failed outright, the map is broken.
    expect(failed.length, `the tile route failed outright: ${failed.join(', ')}`).toBe(0);

    // The tiles came back. If the tile host refused them, the network is
    // broken, not the map: the suite says so and does not fail the gate for
    // a third party's outage.
    if (fallbacks.length > 0 && fallbacks.length === requested.length) {
      test.skip(
        true,
        `the tile host refused every tile (${fallbacks.length} fallbacks) - the map asked, the network did not answer`
      );
    }

    expect(total).toBeGreaterThan(0);
    expect(painted).toBe(total);
  });

  test('the tiles are painted inside the map, not beside it', async ({ page }) => {
    await page.goto(`${FRONTEND_URL}/search?q=apartment%20in%20Krakow`);

    const map = mapLocator(page);
    await expect(map).toBeVisible({ timeout: 60_000 });

    // Whichever provider draws, its painting surface is inside the map's own
    // box and fills it: a surface that sits outside would not be a drawn map.
    await expect
      .poll(
        async () =>
          page.evaluate(() => {
            const containers = Array.from(document.querySelectorAll('[role="application"]'));
            for (const container of containers) {
              const surface =
                container.querySelector('.maplibregl-canvas') ||
                container.querySelector('.leaflet-tile');
              if (!surface) continue;
              const a = container.getBoundingClientRect();
              const b = surface.getBoundingClientRect();
              if (
                b.width > 0 &&
                b.height > 0 &&
                b.left >= a.left - 1 &&
                b.right <= a.right + 1 &&
                b.top >= a.top - 1 &&
                b.bottom <= a.bottom + 1
              ) {
                return true;
              }
            }
            return false;
          }),
        { timeout: 60_000 }
      )
      .toBe(true);
  });
});
