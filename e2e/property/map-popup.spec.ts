/**
 * The map popup E2E tests.
 *
 * A marker on the map is a listing, and a listing has a page of its own. The
 * popup is where a reader sees that a marker is a listing at all, so the
 * popup is where the link to the page belongs.
 *
 * The default map is MapLibre over OpenFreeMap; the Leaflet fallback and the
 * Mapbox variant are opt-in. The selectors accept either of the two keyless
 * drawings.
 */

import { test, expect } from '@playwright/test';

import { mockSearchSuccess } from '../mocks';

test.describe('The map popup', () => {
  test('opens the property page of the listing it names', async ({ page }) => {
    await page.route('**/api/v1/search*', mockSearchSuccess);

    await page.goto('/en/search?q=Berlin');

    // The map is loaded on demand, so it takes a moment to be on the screen.
    const map = page.locator('[role="application"][aria-label="Property map"]');
    await expect(map).toBeVisible({ timeout: 15000 });

    const markers = page.locator('[data-testid="map-price-pin"], .leaflet-marker-icon');
    await expect.poll(async () => await markers.count(), { timeout: 15000 }).toBeGreaterThan(0);

    // A marker is a listing: the click opens its page. The default MapLibre
    // map navigates on the click; the Leaflet fallback opens the popup whose
    // link goes to that same page.
    await markers.first().click();

    const link = page.locator(
      '.maplibregl-popup-content a[href*="/property/"], .leaflet-popup-content a[href*="/property/"]'
    );
    await expect
      .poll(
        async () => {
          if (/\/en\/property\/prop-\d+/.test(page.url())) return 'navigated';
          if ((await link.count()) > 0) return 'popup';
          return null;
        },
        { timeout: 15000 }
      )
      .not.toBeNull();

    if (/\/en\/property\/prop-\d+/.test(page.url())) {
      expect(page.url()).toMatch(/\/en\/property\/prop-\d+/);
    } else {
      await expect(link).toBeVisible({ timeout: 15000 });
      const href = await link.getAttribute('href');
      expect(href).toMatch(/\/en\/property\/prop-\d+/);
    }
  });
});
