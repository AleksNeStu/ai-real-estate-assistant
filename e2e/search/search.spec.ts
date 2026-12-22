/**
 * Search flow E2E tests.
 * Tests property search, filtering, map view, and export functionality.
 */

import { test, expect } from '../conftest';
import type { Page } from '@playwright/test';
import { mockSearchSuccess, mockSearchEmpty, mockExportSuccess } from '../mocks';

const PROPERTY_MAP = '[role="application"][aria-label="Property map"]';

/**
 * The zoom level of the map on the page right now.
 *
 * The default provider is MapLibre, which exposes its live zoom on the map
 * element's `data-zoom`. The opt-in Leaflet fallback carries the zoom in its
 * tile URLs instead.
 */
async function tileZooms(page: Page): Promise<number[]> {
  return page.evaluate((selector) => {
    const maplibre = document.querySelector(`${selector} [data-testid="property-map-maplibre"]`);
    if (maplibre) {
      const zoom = Number(maplibre.getAttribute('data-zoom'));
      return Number.isFinite(zoom) ? [zoom] : [];
    }
    const zoomOf = (node: Element) =>
      Number(node.getAttribute('src')?.match(/\/api\/tiles\/(\d+)\//)?.[1] ?? NaN);
    return Array.from(document.querySelectorAll(`${selector} .leaflet-tile`))
      .map(zoomOf)
      .filter((zoom) => Number.isFinite(zoom));
  }, PROPERTY_MAP);
}

/** How much of the map is covered by its canvas or tiles. */
async function tileCoverage(page: Page): Promise<{ covered: number; total: number }> {
  return page.evaluate((selector) => {
    const map = document.querySelector(selector);
    if (!map) return { covered: 0, total: 1 };
    const box = map.getBoundingClientRect();
    const canvas = map.querySelector<HTMLCanvasElement>('.maplibregl-canvas');
    if (canvas) {
      const rect = canvas.getBoundingClientRect();
      const covers =
        rect.width >= box.width - 2 && rect.height >= box.height - 2 && rect.width > 0;
      return { covered: covers ? 1 : 0, total: 1 };
    }
    const tiles = Array.from(map.querySelectorAll('.leaflet-tile'))
      .map((tile) => tile.getBoundingClientRect())
      .filter((rect) => rect.width > 0 && rect.height > 0);
    let covered = 0;
    let total = 0;
    for (let i = 1; i < 8; i++) {
      for (let j = 1; j < 4; j++) {
        const x = box.left + (box.width * i) / 8;
        const y = box.top + (box.height * j) / 4;
        total += 1;
        if (tiles.some((r) => x >= r.left - 1 && x <= r.right + 1 && y >= r.top - 1 && y <= r.bottom + 1)) {
          covered += 1;
        }
      }
    }
    return { covered, total };
  }, PROPERTY_MAP);
}

async function openSearchMap(page: Page, searchPage: import('../page-objects').SearchPage) {
  await page.route('**/api/v1/search*', mockSearchSuccess);
  await searchPage.navigate();
  await searchPage.search('Berlin');
  await searchPage.switchToMapView();
  const map = page.locator(PROPERTY_MAP);
  await expect(map).toBeVisible({ timeout: 15000 });
  await expect.poll(async () => (await tileZooms(page)).length, { timeout: 15000 }).toBeGreaterThan(0);
  return map;
}

test.describe('Search Flows', () => {
  test.describe('Basic Search', () => {
    test('should display search interface @smoke', async ({ authenticatedSearchPage }) => {
      await authenticatedSearchPage.navigate();

      // Verify search elements are visible
      await expect(authenticatedSearchPage.searchInput).toBeVisible();
      await expect(authenticatedSearchPage.searchButton).toBeVisible();
    });

    test('should perform search and display results', async ({ authenticatedSearchPage, page }) => {
      // Mock search API
      await page.route('**/api/v1/search*', mockSearchSuccess);

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('2 bedroom apartment in Berlin');

      // Verify results are displayed
      await expect(authenticatedSearchPage.resultsContainer).toBeVisible({ timeout: 15000 });
      expect(await authenticatedSearchPage.getResultCount()).toBeGreaterThan(0);
    });

    test('should display no results message for empty search', async ({
      authenticatedSearchPage,
      page,
    }) => {
      // Mock empty search results
      await page.route('**/api/v1/search*', mockSearchEmpty);

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('nonexistent property xyz123');

      // Verify no results message
      await expect(authenticatedSearchPage.noResultsMessage).toBeVisible({ timeout: 10000 });
    });

    test('should display loading state during search', async ({
      authenticatedSearchPage,
      page,
    }) => {
      // Mock delayed search response
      await page.route('**/api/v1/search*', async (route) => {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        await mockSearchSuccess(route);
      });

      await authenticatedSearchPage.navigate();

      // Start search
      await authenticatedSearchPage.searchInput.fill('apartment');
      await authenticatedSearchPage.searchButton.click();

      // Verify loading indicator appears
      await expect(authenticatedSearchPage.loadingSpinner).toBeVisible({ timeout: 2000 });

      // Wait for results
      await authenticatedSearchPage.waitForResults();
    });
  });

  test.describe('Filters', () => {
    test('should apply price range filter', async ({ authenticatedSearchPage, page }) => {
      await page.route('**/api/v1/search*', mockSearchSuccess);

      await authenticatedSearchPage.navigate();

      // Open filters panel if collapsed
      const filtersToggle = page.getByRole('button', { name: /filters|filter/i });
      if (await filtersToggle.isVisible()) {
        await filtersToggle.click();
      }

      // Set price range
      await authenticatedSearchPage.setPriceRange(500, 1500);

      // Apply filters
      await authenticatedSearchPage.applyFilters();

      // Verify search was triggered with filters
      await expect(authenticatedSearchPage.resultsContainer).toBeVisible({ timeout: 15000 });
    });

    test('should filter by minimum rooms', async ({ authenticatedSearchPage, page }) => {
      await page.route('**/api/v1/search*', mockSearchSuccess);

      await authenticatedSearchPage.navigate();

      // Open filters panel if collapsed
      const filtersToggle = page.getByRole('button', { name: /filters|filter/i });
      if (await filtersToggle.isVisible()) {
        await filtersToggle.click();
      }

      // Set minimum rooms
      await authenticatedSearchPage.setMinRooms(2);
      await authenticatedSearchPage.applyFilters();

      await expect(authenticatedSearchPage.resultsContainer).toBeVisible({ timeout: 15000 });
    });
  });

  test.describe('View Toggle', () => {
    test('should toggle between list and map view', async ({ authenticatedSearchPage, page }) => {
      await page.route('**/api/v1/search*', mockSearchSuccess);

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('Berlin');

      // Check initial view (should be list by default)
      await expect(authenticatedSearchPage.listContainer).toBeVisible();

      // Switch to map view
      await authenticatedSearchPage.switchToMapView();
      await expect(authenticatedSearchPage.mapContainer).toBeVisible({ timeout: 5000 });

      // Switch back to list view
      await authenticatedSearchPage.switchToListView();
      await expect(authenticatedSearchPage.listContainer).toBeVisible({ timeout: 5000 });
    });

    test('should display property markers on map', async ({ authenticatedSearchPage, page }) => {
      await page.route('**/api/v1/search*', mockSearchSuccess);

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('Berlin');
      await authenticatedSearchPage.switchToMapView();

      // The map is loaded on demand (dynamic import), so it takes a moment
      // until it is on the screen.
      const map = page.locator('[role="application"][aria-label="Property map"]');
      await expect(map).toBeVisible({ timeout: 15000 });

      // Every listing pinned on the map is a DOM marker, whichever provider draws.
      const markers = page.locator(
        '[data-testid="map-price-pin"], [data-testid="map-cluster"], .leaflet-marker-icon'
      );
      await expect.poll(async () => await markers.count(), { timeout: 15000 }).toBeGreaterThan(0);
    });

    test('on a phone the map is visible above the results and the view toggle works', async ({
      authenticatedSearchPage,
      page,
    }) => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.route('**/api/v1/search*', mockSearchSuccess);

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('Berlin');

      const frame = page.getByTestId('search-map-frame');
      await expect(frame).toBeVisible({ timeout: 15000 });
      await expect(page.locator('.maplibregl-canvas')).toBeVisible({ timeout: 15000 });

      const markers = page.locator(
        '[data-testid="map-price-pin"], [data-testid="map-cluster"], .leaflet-marker-icon'
      );
      await expect.poll(async () => await markers.count(), { timeout: 15000 }).toBeGreaterThan(0);

      const layout = await page.evaluate(() => {
        const frameBox = document
          .querySelector('[data-testid="search-map-frame"]')
          ?.getBoundingClientRect();
        const resultsBox = document
          .querySelector('[data-testid="search-results"]')
          ?.getBoundingClientRect();
        if (!frameBox || !resultsBox) return null;
        return { frameY: frameBox.y, resultsY: resultsBox.y, viewportHeight: innerHeight };
      });
      expect(layout).not.toBeNull();
      expect(layout!.frameY).toBeLessThan(layout!.resultsY);
      expect(layout!.frameY).toBeLessThan(layout!.viewportHeight);

      // The phone toggle above the map narrows the view to the list and
      // brings the map back without hunting down the results list.
      const mapPane = page.getByTestId('search-map');
      await mapPane.getByRole('button', { name: /^list$/i }).click();
      await expect(page.getByTestId('search-map')).toHaveCount(0);
      await expect(page.getByTestId('search-results')).toBeVisible();
      await page.getByTestId('search-results').getByRole('button', { name: /^map$/i }).click();
      await expect(page.getByTestId('search-map-frame')).toBeVisible({ timeout: 15000 });

      // Expand and collapse still work at the phone width.
      await page.locator('[data-testid="search-map-frame"] [data-testid="search-map-expand"]').click();
      await expect(page.getByTestId('search-map-frame')).toHaveAttribute('data-expanded', 'true');
      await page.keyboard.press('Escape');
      await expect(page.getByTestId('search-map-frame')).toHaveAttribute('data-expanded', 'false');
    });
  });

  test.describe('Export', () => {
    test('should export results to CSV', async ({ authenticatedSearchPage, page }) => {
      await page.route('**/api/v1/search*', mockSearchSuccess);
      await page.route('**/api/v1/export/properties', mockExportSuccess);

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('Berlin');

      // Start export download
      const downloadPromise = page.waitForEvent('download');

      await authenticatedSearchPage.exportResults('csv');

      const download = await downloadPromise;
      expect(download.suggestedFilename()).toContain('.csv');
    });
  });

  test.describe('Property Details', () => {
    test('should display the property details in the result card', async ({
      authenticatedSearchPage,
      page,
    }) => {
      await page.route('**/api/v1/search*', mockSearchSuccess);

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('Berlin');

      // The result card carries the details of the property. There is no
      // separate page for a single property in the product - the card is the
      // place where the details are shown.
      const propertyCards = await authenticatedSearchPage.getPropertyCards();
      expect(propertyCards.length).toBeGreaterThan(0);

      const firstCard = propertyCards[0];
      await expect(firstCard).toContainText(/Berlin/i);
      await expect(firstCard).toContainText(/\d/);
    });
  });

  test.describe('Error Handling', () => {
    test('should display error message on API failure', async ({
      authenticatedSearchPage,
      page,
    }) => {
      // Mock search API error
      await page.route('**/api/v1/search*', async (route) => {
        await route.fulfill({
          status: 500,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ detail: 'Search failed' }),
        });
      });

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('test');

      // Should show error message
      const errorMessage = authenticatedSearchPage.errorMessage;
      await expect(errorMessage).toBeVisible({ timeout: 10000 });
    });

    test('should show retry button on error', async ({ authenticatedSearchPage, page }) => {
      let failCount = 0;

      // Mock search API with retry behavior
      await page.route('**/api/v1/search*', async (route) => {
        failCount++;
        if (failCount <= 1) {
          await route.fulfill({
            status: 500,
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ detail: 'Search failed' }),
          });
        } else {
          await mockSearchSuccess(route);
        }
      });

      await authenticatedSearchPage.navigate();
      await authenticatedSearchPage.search('test');

      // Should show retry button
      const retryButton = page.getByRole('button', { name: /retry|try again/i });
      await expect(retryButton).toBeVisible({ timeout: 10000 });

      // Click retry
      await retryButton.click();

      // Should show results after retry
      await expect(authenticatedSearchPage.resultsContainer).toBeVisible({ timeout: 15000 });
    });
  });

  test.describe('Map gestures', () => {
    test('Ctrl+wheel over the map zooms; a plain wheel leaves the zoom and scrolls the page', async ({
      authenticatedSearchPage,
      page,
    }) => {
      const map = await openSearchMap(page, authenticatedSearchPage);
      await map.scrollIntoViewIfNeeded();

      const box = await map.boundingBox();
      expect(box).not.toBeNull();
      const x = box!.x + box!.width / 2;
      const y = box!.y + box!.height / 2;
      await page.mouse.move(x, y);

      // A plain wheel scrolls the page: the map does not swallow it.
      const scrollBefore = await page.evaluate(() => window.scrollY);
      const zoomsBefore = await tileZooms(page);
      await page.mouse.wheel(0, 300);
      await page.waitForTimeout(300);
      const scrollAfter = await page.evaluate(() => window.scrollY);
      expect(scrollAfter, 'a plain wheel over the map did not scroll the page').toBeGreaterThan(
        scrollBefore
      );
      expect(await tileZooms(page)).toEqual(zoomsBefore);

      // Ctrl+wheel zooms the map around the pointer.
      await map.scrollIntoViewIfNeeded();
      const box2 = await map.boundingBox();
      await page.mouse.move(box2!.x + box2!.width / 2, box2!.y + box2!.height / 2);
      const before = await tileZooms(page);
      const zoomBefore = Math.max(...before);
      await page.keyboard.down('Control');
      await page.mouse.wheel(0, -100);
      await page.keyboard.up('Control');
      await expect
        .poll(async () => Math.max(...(await tileZooms(page))), { timeout: 10000 })
        .toBeGreaterThan(zoomBefore);
    });

    test('the tiles cover the map again after the window changes size', async ({
      authenticatedSearchPage,
      page,
    }) => {
      await openSearchMap(page, authenticatedSearchPage);
      await expect
        .poll(async () => {
          const { covered, total } = await tileCoverage(page);
          return total > 0 && covered === total;
        }, { timeout: 10000 })
        .toBe(true);

      const viewport = page.viewportSize()!;
      await page.setViewportSize({
        width: Math.max(360, viewport.width - 280),
        height: Math.max(520, viewport.height - 180),
      });

      await expect
        .poll(async () => {
          const { covered, total } = await tileCoverage(page);
          return total > 0 && covered === total;
        }, { timeout: 10000 })
        .toBe(true);
    });
  });
});
