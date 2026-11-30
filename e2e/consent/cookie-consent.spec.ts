/**
 * The cookie banner, from a first visit.
 *
 * The rest of the suite starts with the banner already answered
 * (playwright.config.ts). This spec starts clean and proves the contract:
 * nothing but necessary cookies before an answer, reject and accept of equal
 * weight, a "no" keeps the analytics cookie away, a "yes" lets it in, and the
 * footer's "Cookie settings" brings the choice back.
 */

import { test, expect, type Page } from '@playwright/test';

import { mockLandingApis } from '../mocks';

test.use({ storageState: { cookies: [], origins: [] } });

async function cookieNames(page: Page): Promise<string[]> {
  return (await page.context().cookies()).map((c) => c.name);
}

test.describe('The cookie banner', () => {
  test('asks first, and a "no" keeps the analytics cookie away', async ({ page }) => {
    await mockLandingApis(page);
    await page.goto('/en');

    const banner = page.getByTestId('cookie-consent');
    await expect(banner).toBeVisible({ timeout: 15000 });
    expect(await cookieNames(page)).not.toContain('visitor_id');

    const reject = banner.getByRole('button', { name: 'Reject' });
    const accept = banner.getByRole('button', { name: 'Accept' });
    const [r, a] = await Promise.all([reject.boundingBox(), accept.boundingBox()]);
    expect(r && a && Math.abs(r.height - a.height) < 1).toBe(true);

    await reject.click();
    await expect(banner).toHaveCount(0);

    // A click that reports itself still works, and still stores nothing.
    await page.reload();
    await expect(page.getByTestId('cookie-consent')).toHaveCount(0);
    expect(await cookieNames(page)).toContain('cookie_consent');
    expect(await cookieNames(page)).not.toContain('visitor_id');
  });

  test('a "yes" lets the visitor id in, and the footer brings the choice back', async ({
    page,
  }) => {
    await mockLandingApis(page);
    await page.goto('/en/tools');

    await page.getByTestId('cookie-consent').getByRole('button', { name: 'Accept' }).click();
    // An attributed arrival is what reads the visitor id (lib/attribution.ts).
    await page.goto('/en/tools?from=landing_features');
    await expect
      .poll(async () => cookieNames(page), { timeout: 15000 })
      .toContain('visitor_id');

    await page.getByRole('button', { name: 'Cookie settings' }).click();
    const analytics = page.getByRole('checkbox', { name: 'Analytics' });
    await expect(analytics).toBeChecked();
    // The switch draws its own track over the visually hidden checkbox; a
    // person clicks the track.
    await page.locator('label', { has: analytics }).click();
    await expect(analytics).not.toBeChecked();
    await page.getByRole('button', { name: 'Save my choice' }).click();
    expect(await cookieNames(page)).not.toContain('visitor_id');
  });

  test('the privacy page lists the cookies', async ({ page }) => {
    await page.goto('/en/privacy#cookies');
    const section = page.locator('#cookies');
    await expect(section).toBeVisible({ timeout: 15000 });
    await expect(section).toContainText('visitor_id');
    await expect(section).toContainText('cookie_consent');
  });
});
