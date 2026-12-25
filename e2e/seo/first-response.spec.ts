/**
 * What a reader without scripts gets.
 *
 * Most answer engines do not run JavaScript. Every public page used to send
 * them a spinner, with the content parked in a hidden block behind it. These
 * checks read the page the way they do.
 */

import { expect, test } from '@playwright/test';

const PAGES = [
  '',
  '/search',
  '/chat',
  '/city-overview',
  '/market-trends',
  '/valuation',
  '/tools',
  '/knowledge',
  '/agents',
  '/showcase',
  '/metrics',
  '/analytics',
  '/cma',
];

test.describe('Without JavaScript', () => {
  test.use({ javaScriptEnabled: false });

  for (const path of PAGES) {
    test(`/en${path} has its heading and its text in the first response`, async ({ page }) => {
      const response = await page.goto(`/en${path}`);
      expect(response?.status()).toBe(200);
      const main = page.locator('#main-content');
      // Attached and rendered: a heading for screen readers has no box, but
      // it is not inside a hidden block either.
      await expect(main.locator('h1')).toHaveCount(1);
      expect((await main.innerText()).trim().split(/\s+/).length).toBeGreaterThan(20);
      // A pending boundary (`B:0`) is a page whose content is parked further
      // down in a hidden block. A chart or a map that only the browser can
      // draw leaves a template of another kind, and that one is fine.
      expect(await main.locator('template[id^="B:"]').count()).toBe(0);
      // What a search engine files the page under is in the head, not after it.
      await expect(page.locator('head > title')).toHaveCount(1);
      await expect(page.locator('head > link[rel="canonical"]')).toHaveCount(1);
    });
  }

  test('only the landing says it holds the questions of the FAQ', async ({ page }) => {
    const faqs = () =>
      page
        .locator('script[type="application/ld+json"]')
        .evaluateAll((all) => all.filter((s) => s.textContent!.includes('"FAQPage"')).length);
    await page.goto('/en');
    expect(await faqs()).toBe(1);
    await page.goto('/en/search');
    expect(await faqs()).toBe(0);
  });
});

test.describe('The theme', () => {
  test('is dark in the first byte, and the visitor’s own after a choice', async ({ page, request, isMobile }) => {
    const first = await (await request.get('/en')).text();
    expect(first).toMatch(/<html[^>]*class="dark"/);

    await page.goto('/en');
    await expect(page.locator('html')).toHaveClass(/dark/);
    if (isMobile) await page.getByRole('button', { name: 'Menu' }).click();
    await page.getByRole('button', { name: 'Toggle theme' }).filter({ visible: true }).first().click();
    await expect(page.locator('html')).not.toHaveClass(/dark/);

    const second = await page.request.get('/en');
    expect(await second.text()).not.toMatch(/<html[^>]*class="dark"/);
  });
});

test.describe('The tools for an agent', () => {
  test('are refused on the account and the sign-in, and the search form names itself once', async ({ request }) => {
    for (const path of ['/en/settings', '/en/auth/login', '/en/admin/monitoring']) {
      const response = await request.get(path);
      expect(response.headers()['permissions-policy']).toContain('tools=()');
    }
    const landing = await (await request.get('/en')).text();
    expect(landing.match(/toolname="/g)).toHaveLength(1);
    expect(landing).not.toContain('toolautosubmit');
  });
});
