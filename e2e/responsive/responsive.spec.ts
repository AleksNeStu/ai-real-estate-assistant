/**
 * The narrow widths.
 *
 * The suite ran at one viewport for a long time, so a layout that breaks at
 * the phone width landed green. The four-column row of the landing
 * instrument needed 344px and the row has 340px there, and the routes of the
 * "More" menu were nowhere in the phone menu - a phone visitor could not
 * reach them at all.
 *
 * These are the assertions that hold at every width the project declares:
 * the three surfaces of the product fit the width they are shown in, and the
 * thing that broke is broken no more. The baselines next to them are the
 * record of what each surface looked like at each size.
 */

import { Page, TestInfo, Locator } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

import { test, expect } from '../conftest';
import { mockLandingApis, mockChatSuccess, mockSearchSuccess } from '../mocks';

/**
 * Scroll the window and read where the header sits afterwards.
 *
 * The header is sticky: whatever the page does underneath it, it stays at
 * the top of the window. It did not - `overflow-x: hidden` on the body made
 * the body the scroll container and left the header with nothing to stick
 * to, so it scrolled away with the page.
 */
async function headerTopAfterScroll(
  page: Page,
  distance = 300
): Promise<{ top: number; scrolled: number }> {
  await page.evaluate((y) => window.scrollTo(0, y), distance);
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve()))
      )
  );
  return page.evaluate(() => {
    const header = document.querySelector('header');
    return {
      top: header ? header.getBoundingClientRect().top : Number.NaN,
      scrolled: window.scrollY,
    };
  });
}

/**
 * The controls of the top bar that are drawn outside the window, or the
 * navigation that runs into the controls.
 *
 * The page clips its horizontal overflow, so a bar that is too wide shows no
 * scrollbar - it silently pushes a control off the screen. Every control has
 * to sit inside the window and the navigation has to end before the controls
 * begin.
 */
async function topBarOutliers(page: Page): Promise<string[]> {
  return page.locator('header').first().evaluate((el) => {
    const issues: string[] = [];
    const viewport = document.body.clientWidth;
    for (const node of Array.from(el.querySelectorAll('a, button, [data-install]'))) {
      const control = node as HTMLElement;
      if (control.offsetParent === null) continue;
      const rect = control.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;
      if (rect.right > viewport + 1 || rect.left < -1) {
        const name =
          (control.getAttribute('aria-label') || control.textContent || '').trim().slice(0, 40);
        issues.push(
          `${control.tagName.toLowerCase()} "${name}" spans ${Math.round(rect.left)}..${Math.round(
            rect.right
          )} in ${viewport}px`
        );
      }
    }
    const nav = el.querySelector('[data-bar-nav]') as HTMLElement | null;
    const row = el.querySelector('[data-bar-row]') as HTMLElement | null;
    if (nav && row && nav.offsetParent !== null) {
      const controls = row.lastElementChild as HTMLElement | null;
      if (controls) {
        const navRight = nav.getBoundingClientRect().right;
        const controlsLeft = controls.getBoundingClientRect().left;
        if (navRight > controlsLeft + 1) {
          issues.push(
            `the navigation ends at ${Math.round(navRight)} but the controls start at ${Math.round(
              controlsLeft
            )}`
          );
        }
      }
    }
    return issues;
  });
}

/**
 * The width of the document against the width of the window it is shown in.
 *
 * A document wider than its window is a horizontal scrollbar, and a
 * horizontal scrollbar is the thing a phone width is not allowed to have.
 */
async function horizontalOverflow(page: Page): Promise<number> {
  return page.evaluate(() => {
    const doc = document.documentElement;
    return doc.scrollWidth - doc.clientWidth;
  });
}

/**
 * The width of an element's content against the width it has.
 *
 * The instrument clips its overflow, so a row that does not fit is not a
 * scrollbar on the document - it is a price that is cut in half, and the
 * document never learns about it.
 */
async function clippedWidth(element: Locator): Promise<number> {
  return element.evaluate((node) => node.scrollWidth - node.clientWidth);
}

/**
 * The baseline of a surface at the size the project runs.
 *
 * The file is written when it is missing - a deliberate change of the
 * surface replaces the baseline by deleting it and running the suite again.
 * It is the record of what the surface looked like, not a pixel comparison:
 * the fonts of the workstation and of the runner are not the same, so a pixel
 * gate would only measure that.
 */
async function keepBaseline(testInfo: TestInfo, name: string, page: Page): Promise<void> {
  // The baselines live next to the suite that keeps them, one folder per
  // project - the size is the project's own name.
  const dir = path.join(testInfo.config.rootDir, 'baselines', testInfo.project.name);
  const file = path.join(dir, `${name}.png`);
  if (fs.existsSync(file)) return;
  fs.mkdirSync(dir, { recursive: true });
  await page.screenshot({ path: file, fullPage: false });
}

test.describe('The landing', () => {
  test('the walkthrough, its five steps and the exit controls fit the width', async ({ page }, testInfo) => {
    await mockLandingApis(page);
    await page.goto('/en/');

    // The walkthrough of the hero: five numbered steps of the interface.
    const walkthrough = page.getByTestId('walkthrough');
    await expect(walkthrough).toBeVisible({ timeout: 20000 });
    const tabs = walkthrough.getByRole('tab');
    await expect(tabs).toHaveCount(5);

    // The matches step draws the priced rows; the stage clips what does not
    // fit, so a clipped row would be a price cut in half.
    await tabs.nth(1).click();
    const panel = walkthrough.getByRole('tabpanel');
    await expect(panel).toBeVisible();
    expect(await clippedWidth(panel.getByTestId('property-card').first())).toBeLessThanOrEqual(1);

    // The exit controls. The landing was rebuilt: the waitlist sits in the
    // hosted tier now and the open-source material in its own section.
    const open = page.locator('#open');
    const hosted = page.locator('#hosted');
    for (const control of [
      open.getByRole('link', { name: 'Fork it on GitHub' }),
      hosted.getByRole('button', { name: 'Notify me' }),
      open.getByRole('link', { name: 'Talk to the studio' }),
    ]) {
      await expect(control).toBeVisible({ timeout: 15000 });
    }

    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);

    await keepBaseline(testInfo, 'landing', page);
  });

  test('the header stays at the top when the landing scrolls', async ({ page }) => {
    await mockLandingApis(page);
    await page.goto('/en/');
    await expect(page.locator('header').first()).toBeVisible({ timeout: 15000 });

    const { top, scrolled } = await headerTopAfterScroll(page);
    expect(scrolled, 'the landing is too short to scroll').toBeGreaterThan(0);
    expect(Math.abs(top), 'the header scrolled away with the page').toBeLessThanOrEqual(1);
  });
});

test.describe('The search page', () => {
  test('the map is visible on the first phone screen and beside the results on desktop', async ({
    page,
  }) => {
    await page.route('**/api/v1/search*', mockSearchSuccess);
    await page.route('**/api/v1/properties*', mockSearchSuccess);

    await page.goto('/en/search');

    const map = page.getByTestId('search-map');
    const results = page.getByTestId('search-results');
    await expect(map).toBeVisible({ timeout: 20000 });
    await expect(results).toBeVisible({ timeout: 20000 });

    // Desktop keeps the three columns, the map on the right of the results.
    // On a phone the map must be the first pane under the query bar: it used
    // to stand after the whole results list, a couple of thousand pixels
    // down, so the visitor never saw a map on the default "map" view.
    const boxes = await page.evaluate(() => {
      const mapBox = document.querySelector('[data-testid="search-map"]')?.getBoundingClientRect();
      const resultsBox = document
        .querySelector('[data-testid="search-results"]')
        ?.getBoundingClientRect();
      const frameBox = document
        .querySelector('[data-testid="search-map-frame"]')
        ?.getBoundingClientRect();
      if (!mapBox || !resultsBox || !frameBox) return null;
      return {
        mapX: mapBox.x,
        mapY: mapBox.y,
        frameY: frameBox.y,
        resultsX: resultsBox.x,
        resultsY: resultsBox.y,
        width: window.innerWidth,
        height: window.innerHeight,
      };
    });

    expect(boxes).not.toBeNull();
    const { mapX, mapY, frameY, resultsX, resultsY, width, height } = boxes!;

    if (width >= 1024) {
      // The desktop: the map is the third column, on the right of the results.
      expect(mapX).toBeGreaterThan(resultsX);
    } else {
      // The phone: the map is above the results and its frame starts inside
      // the first screen, not after the results list.
      expect(mapY).toBeLessThan(resultsY);
      expect(frameY).toBeLessThan(height);
    }
  });

  test('the map and the filters fit the width', async ({ page }, testInfo) => {
    await page.route('**/api/v1/search*', mockSearchSuccess);
    await page.route('**/api/v1/properties*', mockSearchSuccess);

    await page.goto('/en/search');

    // The map pane.
    await expect(page.getByTestId('search-map')).toBeVisible({ timeout: 20000 });

    // The filters are behind the toggle below the `lg` breakpoint - the
    // pane is the same one, collapsed. Opening it is what the visitor does.
    const toggle = page.getByTestId('search-filters-toggle');
    if (await toggle.isVisible().catch(() => false)) {
      await toggle.click();
    }
    await expect(page.locator('#min-price')).toBeVisible({ timeout: 10000 });

    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);

    await keepBaseline(testInfo, 'search', page);
  });

  test('the header stays at the top when the page scrolls', async ({ page }) => {
    await page.route('**/api/v1/search*', mockSearchSuccess);
    await page.route('**/api/v1/properties*', mockSearchSuccess);

    await page.goto('/en/search');
    await expect(page.getByTestId('search-map')).toBeVisible({ timeout: 20000 });

    const { top } = await headerTopAfterScroll(page);
    expect(Math.abs(top), 'the header scrolled away with the page').toBeLessThanOrEqual(1);
  });

  test('the three panes stay inside the page measure at 1920px', async ({ page }) => {
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.route('**/api/v1/search*', mockSearchSuccess);
    await page.route('**/api/v1/properties*', mockSearchSuccess);

    await page.goto('/en/search');
    await expect(page.getByTestId('search-map')).toBeVisible({ timeout: 20000 });

    const WIDEST_MEASURE = 1248;
    const panes = await page.evaluate(() => {
      const rect = (selector: string) => {
        const el = document.querySelector(selector);
        if (!el) return null;
        const box = el.getBoundingClientRect();
        return { left: box.left, right: box.right };
      };
      return {
        docWidth: document.body.clientWidth,
        filters: rect('[data-testid="search-filters"]'),
        results: rect('[data-testid="search-results"]'),
        map: rect('[data-testid="search-map"]'),
      };
    });
    // A vertical scrollbar narrows the layout viewport: the measure is
    // centred in what the document can actually use.
    const left = (panes.docWidth - WIDEST_MEASURE) / 2;
    const right = left + WIDEST_MEASURE;

    for (const name of ['filters', 'results', 'map'] as const) {
      const box = panes[name];
      expect(box, `${name} is not drawn`).not.toBeNull();
      expect(box!.left, `${name} starts left of the measure`).toBeGreaterThanOrEqual(left - 1);
      expect(box!.right, `${name} ends right of the measure`).toBeLessThanOrEqual(right + 1);
    }
  });
});

test.describe('The chat', () => {
  test('the chat sends and streams at the width', async ({ page, authenticatedChatPage }, testInfo) => {
    await page.route('**/api/v1/chat*', mockChatSuccess);

    await authenticatedChatPage.navigate();
    await authenticatedChatPage.sendMessageAndWaitForResponse('Find me an apartment in Berlin');

    const answer = await authenticatedChatPage.getLastAssistantMessageText();
    expect(answer.length).toBeGreaterThan(0);

    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(1);

    await keepBaseline(testInfo, 'chat', page);
  });

  test('the header stays at the top when the chat page scrolls', async ({
    page,
    authenticatedChatPage,
  }) => {
    await authenticatedChatPage.navigate();
    await expect(page.locator('header').first()).toBeVisible({ timeout: 15000 });

    const { top } = await headerTopAfterScroll(page);
    expect(Math.abs(top), 'the header scrolled away with the page').toBeLessThanOrEqual(1);
  });
});

/**
 * The measures (DESIGN.md §5). On a wide screen every page keeps its column:
 * the content is never wider than the widest measure, 1248px. The data,
 * agent and admin pages used to stretch across the whole window.
 */
test.describe('The page measures on a wide screen', () => {
  const WIDEST_MEASURE = 1248;
  const ROUTES = [
    '/en/tools',
    '/en/valuation',
    '/en/city-overview',
    '/en/market-trends',
    '/en/analytics',
    '/en/knowledge',
    '/en/agents',
    '/en/settings',
    '/en/privacy',
  ];

  for (const route of ROUTES) {
    test(`${route} keeps its column at 1920px`, async ({ page }) => {
      await page.setViewportSize({ width: 1920, height: 1080 });
      await mockLandingApis(page);
      await page.goto(route);
      const main = page.locator('#main-content, main').first();
      await expect(main).toBeVisible({ timeout: 15000 });

      const widest = await main.evaluate((el) => {
        let max = 0;
        for (const child of Array.from(el.children)) {
          const rect = (child as HTMLElement).getBoundingClientRect();
          if (rect.height > 0) max = Math.max(max, rect.width);
        }
        return max;
      });
      expect(widest, `${route} is wider than its measure`).toBeLessThanOrEqual(WIDEST_MEASURE);
    });
  }
});

/**
 * The top bar at phone width. The page clips its horizontal overflow
 * (overflow-x: clip on html and body), so a bar that is too wide shows no
 * scrollbar - it silently pushes the menu button off the screen. Every
 * control of the bar has to sit inside the window at every phone width.
 */
test('every control of the top bar fits a phone screen', async ({ page }) => {
  await mockLandingApis(page);
  for (const width of [320, 360, 375, 390]) {
    await page.setViewportSize({ width, height: 800 });
    for (const route of ['/en', '/en/auth/login', '/en/search']) {
      await page.goto(route);
      const header = page.locator('header').first();
      await expect(header).toBeVisible({ timeout: 15000 });
      // Let the bar measure itself before it is read.
      await page.waitForTimeout(50);
      const outside = await topBarOutliers(page);
      expect(outside, `${route} at ${width}px: ${outside.join('; ')}`).toEqual([]);
    }
  }
});

/**
 * The widest answers the bar can get: the build stamp and a star count.
 * Mocked over `mockLandingApis`, so a test that calls it last owns the two
 * routes.
 */
async function mockWidestBar(page: Page): Promise<void> {
  await mockLandingApis(page);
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
        build: { sha: '0123456789abcdef0123456789abcdef01234567', commit_url: 'https://github.com/AleksNeStu/ai-real-estate-assistant' }, // pragma: allowlist secret
      }),
    });
  });
  await page.route('**/api/v1/meta/repo', async (route) => {
    await route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo: 'AleksNeStu/ai-real-estate-assistant', repo_url: 'https://github.com/AleksNeStu/ai-real-estate-assistant', stars: 1248, forks: 120 }),
    });
  });
}

/**
 * The widest the bar can get at a phone width: the build stamp, the star
 * count, the install offer and an account whose answer is still in flight.
 * None of them may push a control out of the window, and the menu must open.
 */
test('the top bar fits every state at a phone width', async ({ page }) => {
  await page.context().addCookies([
    { name: 'csrf_token', value: 'test-csrf', domain: 'localhost', path: '/' },
  ]);
  await mockWidestBar(page);

  for (const width of [320, 360, 375, 390]) {
    await page.setViewportSize({ width, height: 800 });

    let releaseMe: () => void = () => {};
    const held = new Promise<void>((resolve) => {
      releaseMe = resolve;
    });
    // The account is still being answered: the bar draws its skeleton.
    await page.route('**/api/v1/auth/me', async (route) => {
      await held;
      await route.fulfill({ status: 401, headers: { 'Content-Type': 'application/json' }, body: '{}' });
    });

    for (const route of ['/en', '/en/search']) {
      await page.goto(route);
      const header = page.locator('header').first();
      await expect(header).toBeVisible({ timeout: 15000 });
      // The browser can install the app: the bar is offered the install action.
      await page.evaluate(() => window.dispatchEvent(new Event('pwa-install-available')));
      await page.waitForTimeout(100);

      const closed = await topBarOutliers(page);
      expect(closed, `${route} at ${width}px: ${closed.join('; ')}`).toEqual([]);

      const menu = header.locator('[data-bar-menu]');
      await expect(menu).toBeVisible();
      await menu.click();
      const panel = page.getByTestId('top-bar-menu');
      await expect(panel).toBeVisible();
      const open = await topBarOutliers(page);
      expect(open, `${route} at ${width}px with the menu open: ${open.join('; ')}`).toEqual([]);
      await menu.click();
    }

    releaseMe();
    await page.unroute('**/api/v1/auth/me');
  }
});

/**
 * Between the phone and the page measure the bar sheds what it cannot hold:
 * the navigation moves into the menu, and whatever is left fits the row.
 */
test('the top bar fits every state between the phone and the wide screen', async ({ page }) => {
  await mockWidestBar(page);
  for (const width of [1024, 1152, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const route of ['/en', '/en/search']) {
      await page.goto(route);
      const header = page.locator('header').first();
      await expect(header).toBeVisible({ timeout: 15000 });
      await page.evaluate(() => window.dispatchEvent(new Event('pwa-install-available')));
      await page.waitForTimeout(100);

      const closed = await topBarOutliers(page);
      expect(closed, `${route} at ${width}px: ${closed.join('; ')}`).toEqual([]);

      const menu = header.locator('[data-bar-menu]');
      if (await menu.isVisible().catch(() => false)) {
        await menu.click();
        await expect(page.getByTestId('top-bar-menu')).toBeVisible();
        const open = await topBarOutliers(page);
        expect(open, `${route} at ${width}px with the menu open: ${open.join('; ')}`).toEqual([]);
        await menu.click();
      }
    }
  }
});
