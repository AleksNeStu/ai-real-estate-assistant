/**
 * The landing E2E tests.
 *
 * The landing is the open face of the project: it explains the thing and
 * gets the visitor into it. Its surfaces are the hero that asks for an address,
 * the catalogue numbers that come from the API, the waitlist that notes an
 * address, and the studio strip that records the outbound click.
 *
 * Every assertion is on a stable handle - a test id, a route, a request -
 * and never on the shape of the page.
 */

import { test, expect } from '@playwright/test';
import { mockLandingApis } from '../mocks';

test.describe('The Landing', () => {
  test.beforeEach(async ({ page }) => {
    await mockLandingApis(page);
  });

  test('the hero opens the answer for an address @smoke', async ({ page }) => {
    await page.goto('/en/');

    // The hero is a plain form: the three fields become the link of the answer,
    // and the "ł" of the street is still in it. Without a backend the town keeps the
    // letters of the link.
    const form = page.locator('form[toolname="open_price_answer"]');
    await expect(form).toBeVisible({ timeout: 15000 });
    await form.getByLabel('City').fill('Kraków');
    await form.getByLabel('Street').fill('ul. Długa 5');
    await form.getByLabel('Area, m²').fill('55');
    await form.getByRole('button').click();

    await expect(page).toHaveURL(/\/en\/valuation\/krakow~d_luga~55~x/, { timeout: 15000 });
    await expect(page.getByRole('heading', { level: 1 })).toContainText(/Długa, Krak[óo]w/);
  });

  test('the search is one quiet link away', async ({ page }) => {
    await page.goto('/en/');

    await page.getByRole('link', { name: /Looking for a flat/ }).click();
    await expect(page).toHaveURL(/\/en\/search/, { timeout: 15000 });
  });

  test('the measured accuracy leads to how it was measured', async ({ page }) => {
    await page.goto('/en/');

    await page.getByTestId('accuracy').getByRole('link').click();
    await expect(page).toHaveURL(/\/en\/metrics.*#accuracy/, { timeout: 15000 });
    await expect(page.locator('#accuracy')).toBeInViewport();
  });

  test('the catalogue numbers come from the API', async ({ page }) => {
    await page.goto('/en/');

    // The mock answers with 250 properties and 15 agents - the page states
    // what the API said, so a hard-coded number would not show up here.
    await expect(page.getByText(/250 properties · 15 agents/).first()).toBeVisible({
      timeout: 15000,
    });
    await expect(page.getByText('Kraków').first()).toBeVisible();
  });

  test('the waitlist posts a visitor', async ({ page }) => {
    const posted: string[] = [];
    // The route is registered after the shared mock, so it answers the
    // request and keeps the body for the assertion.
    await page.route('**/api/v1/leads/visitor', async (route) => {
      posted.push(route.request().postData() ?? '');
      await route.fulfill({
        status: 200,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: 'lead-mock-visitor', visitor_id: 'visitor-mock' }),
      });
    });

    await page.goto('/en/');

    const field = page.locator('#waitlist-email');
    await expect(field).toBeVisible({ timeout: 15000 });
    await field.fill('visitor@example.com');
    await field.locator('xpath=..').locator('button[type="submit"]').click();

    await expect.poll(() => posted.length, { timeout: 15000 }).toBeGreaterThan(0);
    expect(posted.join(' ')).toContain('propvector_waitlist');
    expect(posted.join(' ')).toContain('visitor@example.com');
  });

  test('the hero walks through five steps of the product without a request', async ({ page }) => {
    // The first screen shows the path from a sentence to the official price
    // in five numbered steps of the real interface. They are drawn from a
    // snapshot, so the landing asks the catalogue nothing to show them.
    const searches: string[] = [];
    page.on('request', (request) => {
      if (/\/api\/v1\/search/.test(request.url())) searches.push(request.url());
    });

    await page.goto('/en/');

    const walkthrough = page.getByTestId('walkthrough');
    const tabs = walkthrough.getByRole('tab');
    await expect(tabs).toHaveCount(5, { timeout: 15000 });
    await expect(tabs.first()).toHaveAttribute('aria-selected', 'true');

    // A keyboard moves through the steps, and the step shows its panel.
    await tabs.first().focus();
    await page.keyboard.press('End');
    await expect(tabs.nth(4)).toHaveAttribute('aria-selected', 'true');
    await page.keyboard.press('Home');
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowRight');
    await expect(walkthrough.getByTestId('place-figures')).toBeVisible();

    // The visible pause holds it.
    await walkthrough.getByRole('button', { name: 'Pause the walkthrough' }).click();
    await expect(walkthrough.getByRole('button', { name: 'Play the walkthrough' })).toBeVisible();

    expect(searches).toEqual([]);
  });

  test('the three exits offer the same control', async ({ page }) => {
    // The strip had three primary controls that were not the same control:
    // one was a bare text link, one was a button whose label sat at the top
    // of its box, and the padding and the focus ring differed between them.
    // The three cards are the same card, so the controls are the same
    // control - that is what this holds.
    //
    // The landing was rebuilt: the hosted tier (with the waitlist) is its
    // own section now and the open-source material is another one. The
    // three controls did not become three different controls because they
    // moved - they are still the exits of the same page.
    await page.goto('/en/');

    // Each control in its own section, not the whole page: the footer
    // carries links of its own.
    const open = page.locator('#open');
    const hosted = page.locator('#hosted');
    const fork = open.getByRole('link', { name: 'Fork it on GitHub' });
    const notify = hosted.getByRole('button', { name: 'Notify me' });
    const talk = open.getByRole('link', { name: 'Talk to the studio' });

    for (const control of [fork, notify, talk]) {
      await expect(control).toBeVisible({ timeout: 15000 });
    }

    const heights = await Promise.all(
      [fork, notify, talk].map(async (control) =>
        Math.round((await control.boundingBox())?.height ?? 0)
      )
    );
    expect(new Set(heights).size).toBe(1);

    const surfaces = await Promise.all(
      [fork, notify, talk].map((control) =>
        control.evaluate((element) => getComputedStyle(element).backgroundColor)
      )
    );
    expect(new Set(surfaces).size).toBe(1);

    // The three secondary links are one size as well.
    const links = [
      open.getByRole('link', { name: /Suggest something/ }),
      hosted.getByRole('link', { name: /propvectorai\.com/ }),
      open.getByRole('link', { name: /Commercial/ }),
    ];
    const sizes = await Promise.all(
      links.map((link) => link.evaluate((element) => getComputedStyle(element).fontSize))
    );
    expect(new Set(sizes).size).toBe(1);
  });

  test('the studio strip records the outbound click', async ({ page }) => {
    // The outbound link leaves the site; the request it fires on the way
    // out is the measurement.
    const reported: string[] = [];
    await page.route('**/api/v1/analytics/outbound', async (route) => {
      reported.push(route.request().postData() ?? '');
      await route.fulfill({
        status: 200,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tracked: true }),
      });
    });
    // The link opens the studio's own site in a new tab; the test does not
    // follow it out.
    await page.route('**propvectorai.com/**', (route) => route.abort());

    await page.goto('/en/');

    // In the page, not in the bar: the logo carries the product's name too,
    // and it leads nowhere outside.
    const studioLink = page
      .locator('#main-content')
      .getByRole('link', { name: /PropVector AI/ })
      .first();
    await expect(studioLink).toBeVisible({ timeout: 15000 });
    await studioLink.click();

    await expect.poll(() => reported.length, { timeout: 15000 }).toBeGreaterThan(0);
    expect(reported.join(' ')).toContain('propvector');
  });
});
