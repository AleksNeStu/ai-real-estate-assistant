/**
 * The shared map layer, as a visitor meets it.
 *
 * Search, the city overview and an agent's page draw one map
 * (`components/map/`). What is checked here cannot be checked without a real
 * layout: that every mark is inside the frame, on a phone and after the frame
 * changes size, and that a browser without WebGL still gets a map.
 */

import { expect, test, type Page } from '@playwright/test';

import { mockSearchSuccess } from '../mocks';

const CITIES = [
  ['Warsaw', 132],
  ['Kraków', 132],
  ['Wrocław', 131],
  ['Gdańsk', 131],
  ['Poznań', 131],
  ['Łódź', 31],
  ['Katowice', 31],
  ['Lublin', 31],
] as const;

async function mockCatalogue(page: Page): Promise<void> {
  await page.route('**/api/v1/catalogue/stats', (route) =>
    route.fulfill({
      json: {
        total: 750,
        agents: 15,
        currencies: ['PLN'],
        cities: CITIES.map(([name, count]) => ({ name, count })),
      },
    })
  );
  await page.route('**/api/v1/catalogue/cities/*/sales', (route) =>
    route.fulfill({ json: { city: 'x', currency: 'PLN', listings: [] } })
  );
}

/** The marks that stick out of the map's frame, by their text. */
async function marksOutside(page: Page, frame: string): Promise<string[]> {
  return page.locator(frame).evaluate((element) => {
    const box = element.getBoundingClientRect();
    return [...element.querySelectorAll('.map-marker')]
      .map((marker) => ({ text: marker.textContent, box: marker.firstElementChild!.getBoundingClientRect() }))
      .filter(
        ({ box: mark }) =>
          mark.left < box.left || mark.right > box.right || mark.top < box.top || mark.bottom > box.bottom
      )
      .map(({ text }) => text ?? '');
  });
}

test.describe('The city map', () => {
  const FRAME = '[data-testid="city-map-frame"]';

  test.beforeEach(async ({ page }) => {
    await mockCatalogue(page);
  });

  test('opens on every city of the catalogue, and stays on them when the window changes', async ({ page }) => {
    await page.goto('/en/city-overview');
    await expect(page.getByTestId('city-marker')).toHaveCount(8, { timeout: 20000 });
    await expect.poll(() => marksOutside(page, FRAME), { timeout: 10000 }).toEqual([]);

    // The view follows the frame. It used to be set once: a frame that changed
    // size cut the cities off, and one that was briefly taller than the world
    // left the map of Poland on the Congo (`use-maplibre-camera.test.tsx`).
    const size = page.viewportSize()!;
    await page.setViewportSize({ width: Math.round(size.width * 0.8), height: size.height });
    await expect.poll(() => marksOutside(page, FRAME), { timeout: 10000 }).toEqual([]);
    await page.setViewportSize(size);
    await expect.poll(() => marksOutside(page, FRAME), { timeout: 10000 }).toEqual([]);
  });

  test('travels to a picked city and comes back to all of them', async ({ page }) => {
    await page.goto('/en/city-overview');
    const map = page.getByTestId('city-map-maplibre');
    await expect(page.getByTestId('city-marker')).toHaveCount(8, { timeout: 20000 });
    const zoom = async () => Number(await map.getAttribute('data-zoom'));
    const country = await zoom();

    await page.locator('[data-testid="city-row"][data-city="Krakow"]').click();
    await expect.poll(zoom, { timeout: 10000 }).toBeGreaterThan(country + 2);

    await page.getByTestId('city-map-fit').click();
    await expect.poll(zoom, { timeout: 10000 }).toBeLessThan(country + 1);
  });

  test('falls back to the raster map in a browser without WebGL', async ({ page }) => {
    await page.addInitScript(() => {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
        if (type.startsWith('webgl')) return null;
        return (original as (...args: unknown[]) => unknown).call(this, type, ...rest);
      } as typeof original;
    });
    await page.goto('/en/city-overview');
    await expect(page.locator(`${FRAME} .leaflet-container`)).toBeVisible({ timeout: 20000 });
    await expect(page.locator(`${FRAME} .leaflet-marker-icon`)).toHaveCount(8);
  });
});

test.describe('The search map', () => {
  const FRAME = '[data-testid="search-map-frame"]';

  test.beforeEach(async ({ page }) => {
    await page.route('**/api/v1/search', mockSearchSuccess);
    await page.goto('/en/search?q=apartment%20in%20Krak%C3%B3w');
    await expect(page.locator(`${FRAME} .map-marker`).first()).toBeVisible({ timeout: 20000 });
  });

  test('keeps every price inside the frame, also when it fills the window', async ({ page }) => {
    await expect.poll(() => marksOutside(page, FRAME), { timeout: 10000 }).toEqual([]);
    await page.getByTestId('search-map-expand').click();
    await expect(page.locator(FRAME)).toHaveAttribute('data-expanded', 'true');
    await expect.poll(() => marksOutside(page, FRAME), { timeout: 10000 }).toEqual([]);
  });

  test('the heatmap switch changes the map and says what it paints', async ({ page }) => {
    await page.getByRole('button', { name: 'Toggle map filters' }).click();
    await page.getByLabel('Toggle heatmap').check();
    await expect(page.getByTestId('property-map-maplibre')).toHaveAttribute('data-heatmap', 'density');
    await expect(page.locator(FRAME).getByRole('figure')).toBeVisible();
  });

  test('a row and its price light up together', async ({ page, isMobile }) => {
    test.skip(isMobile, 'a touch screen has no pointer to rest on a row'); // quality-gate-allow: no hover on touch
    await page.getByTestId('property-card').first().hover();
    await expect(page.locator(`${FRAME} .map-marker[data-active]`)).toHaveCount(1);
  });

  test('the question is in the address, so a reload asks it again', async ({ page }) => {
    await page.getByTestId('search-input').fill('house in Gdańsk');
    await page.getByTestId('search-submit').click();
    await expect(page).toHaveURL(/q=house\+in\+Gda/);
    await page.reload();
    await expect(page.getByTestId('search-input')).toHaveValue('house in Gdańsk');
  });
});
