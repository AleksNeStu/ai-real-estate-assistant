/**
 * The Top Bar E2E tests.
 *
 * The bar has two variants: the landing one carries the anchors of the
 * landing page, the application one carries the seven links of the app and
 * the More menu. The locale switcher and the theme toggle are in both.
 *
 * The bar is the chrome every page carries, so the assertions name the
 * routes it links to and the labels the catalogue gives it - never the
 * classes of the bar.
 */

import { test, expect } from '@playwright/test';
import { mockLandingApis } from '../mocks';
import { topBarLinkScope } from '../conftest';

test.describe('The Top Bar', () => {
  test('the landing bar carries the anchors of the landing page', async ({ page }) => {
    await mockLandingApis(page);
    await page.goto('/en/');

    const nav = await topBarLinkScope(page);
    await expect(nav.locator('a[href="#features"]')).toBeVisible({ timeout: 15000 });
    await expect(nav.locator('a[href="#data"]')).toBeVisible();
    await expect(nav.locator('a[href="#faq"]')).toBeVisible();

    // The application navigation is not on the landing. The landing's own CTA
    // opens the app at /search; that link is not the application navigation.
    for (const route of ['/chat', '/city-overview', '/analytics', '/tools', '/agents', '/knowledge']) {
      await expect(nav.locator(`a[href$="${route}"]`)).toHaveCount(0);
    }
  });

  test('the application bar carries the seven links and the More menu', async ({ page }) => {
    await page.goto('/en/search');

    const nav = await topBarLinkScope(page);
    for (const route of [
      '/search',
      '/chat',
      '/city-overview',
      '/analytics',
      '/tools',
      '/agents',
      '/knowledge',
    ]) {
      await expect(nav.locator(`a[href$="${route}"]`)).toHaveCount(1);
    }

    // The More menu opens and every row carries the route it opens. Below
    // the `lg` breakpoint there is no More menu: its routes are rows of the
    // menu itself, and each of them carries its route in mono.
    const more = nav.getByRole('button', { name: /more/i });
    if (await more.isVisible().catch(() => false)) {
      await expect(more).toBeVisible({ timeout: 15000 });
      // The menu is client state: a click that lands before the bar hydrates
      // is lost, so open it again if the first click did not take.
      await expect(async () => {
        await more.click();
        await expect(page.locator('a[href$="/market-trends"]').first()).toBeVisible({ timeout: 1500 });
      }).toPass({ timeout: 15000 });
    }

    for (const route of ['/market-trends', '/cma', '/valuation', '/showcase']) {
      await expect(page.locator(`a[href$="${route}"]`).first()).toBeVisible();
    }
  });

  test('the application navigation gives way to the menu when the bar cannot hold it', async ({
    page,
  }) => {
    await mockLandingApis(page);
    // The widest the bar gets: a star count and the build stamp beside the
    // navigation.
    await page.route('**/api/v1/meta/repo', async (route) => {
      await route.fulfill({
        status: 200,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          repo: 'AleksNeStu/ai-real-estate-assistant',
          repo_url: 'https://github.com/AleksNeStu/ai-real-estate-assistant',
          stars: 1248,
          forks: 120,
        }),
      });
    });
    await page.route('**/api/v1/capabilities', async (route) => {
      await route.fulfill({
        status: 200,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          auth: { jwt_enabled: true, demo_user_bypass: false, oauth: { google: false, apple: false } },
          email: { enabled: false, provider: 'dummy' },
          llm: { demo_llm_mode: true, mode: 'local-model', provider: 'minimax', model: 'MiniMax-M3.1-Flash' },
          data: { demo_data_mode: true },
          ingest: { formats: ['.xlsx', '.xls', '.ods', '.csv'], excel: true, register: false },
          lead_capture: { waitlist_enabled: false },
          observability: { error_tracking: false },
          build: {
            sha: '0123456789abcdef0123456789abcdef01234567', // pragma: allowlist secret
            commit_url: 'https://github.com/AleksNeStu/ai-real-estate-assistant',
          },
        }),
      });
    });
    const header = page.locator('header').first();
    const nav = header.locator('[data-bar-nav]');
    const menu = header.locator('[data-bar-menu]');

    // The Polish catalogue is the longest: between the phone and the page
    // measure the navigation no longer fits beside the controls, so it moves
    // into the menu - and the menu opens the same links.
    for (const width of [1024, 1152]) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto('/pl/search');
      await expect(header).toBeVisible({ timeout: 15000 });
      await page.evaluate(() => window.dispatchEvent(new Event('pwa-install-available')));
      // Wait for the bar's own measurement to pick a state.
      await expect(header).toHaveAttribute('data-nav', /^(shown|menu)$/, { timeout: 15000 });

      if (width === 1024) {
        await expect(nav, `the navigation does not fit at ${width}px`).toBeHidden({
          timeout: 15000,
        });
      }
      if (!(await nav.isVisible())) {
        await expect(menu).toBeVisible();
        await menu.click();
        const panel = page.getByTestId('top-bar-menu');
        await expect(panel).toBeVisible();
        await expect(panel.locator('a[href$="/search"]')).toHaveCount(1);
        await expect(panel.locator('a[href$="/chat"]')).toHaveCount(1);
      } else {
        // A touch device draws no classic scrollbar, so the bar has 15px
        // more to work with and the navigation can fit at 1152px. What must
        // hold then is that nothing overflows.
        const overflow = await page.evaluate(() => ({
          scroll: document.documentElement.scrollWidth,
          client: document.body.clientWidth,
          right: Math.round(
            (document.querySelector('[data-bar-row] > div:last-child') as HTMLElement | null)
              ?.getBoundingClientRect().right ?? 0
          ),
        }));
        expect(overflow.scroll).toBeLessThanOrEqual(overflow.client + 1);
        expect(overflow.right, `the controls run past the width at ${width}px`).toBeLessThanOrEqual(
          overflow.client + 1
        );
      }
    }

    // At the page measure the bar holds its navigation again.
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/en/search');
    await expect(header).toBeVisible({ timeout: 15000 });
    await page.evaluate(() => window.dispatchEvent(new Event('pwa-install-available')));
    await expect(nav, 'the navigation fits at 1440px').toBeVisible({ timeout: 15000 });
    await expect(menu).toBeHidden();
  });

  test('the locale switcher offers the locales', async ({ page }) => {
    await page.goto('/en/search');

    // A phone has no room for the switcher in the bar: it lives in the menu.
    const inBar = page.locator('header [data-bar-row] [data-testid="language-switcher"]');
    let switcher = inBar;
    if (!(await inBar.isVisible().catch(() => false))) {
      await page.getByRole('button', { name: 'Menu', exact: true }).click();
      switcher = page.getByTestId('top-bar-menu').locator('[data-testid="language-switcher"]');
    }
    await expect(switcher).toBeVisible({ timeout: 15000 });
    await switcher.click();

    await expect(page.getByRole('menuitem', { name: /English/ })).toBeVisible();
    await expect(page.getByRole('menuitem', { name: /Polski/ })).toBeVisible();
  });

  test('the theme toggle switches the theme', async ({ page }) => {
    await page.goto('/en/search');

    const inBar = page
      .locator('header [data-bar-row]')
      .getByRole('button', { name: /toggle theme/i });
    let toggle = inBar;
    if (!(await inBar.isVisible().catch(() => false))) {
      await page.getByRole('button', { name: 'Menu', exact: true }).click();
      toggle = page.getByTestId('top-bar-menu').getByRole('button', { name: /toggle theme/i });
    }
    await expect(toggle).toBeVisible({ timeout: 15000 });

    const isDark = () =>
      page.evaluate(() => document.documentElement.classList.contains('dark'));

    const before = await isDark();
    await toggle.click();
    await expect.poll(isDark).toBe(!before);
  });
});
