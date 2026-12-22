/**
 * i18n locale E2E tests.
 * Tests locale routing, language switcher, and content translation.
 * Uses direct Playwright imports (no auth required for navigation/locale tests).
 */

import { test, expect, type Locator, type Page } from '@playwright/test';

/**
 * The language switcher the visitor can press at this viewport.
 *
 * The bar shows it from the `sm` breakpoint up; on a phone it lives in the
 * menu behind the bar's menu button (the bar copy is in the document but
 * hidden, so an unscoped locator resolves to the hidden one).
 */
async function openLanguageSwitcher(page: Page): Promise<Locator> {
  const barSwitcher = page.locator('header [data-testid="language-switcher"]').first();
  if (await barSwitcher.isVisible().catch(() => false)) return barSwitcher;
  await page.locator('[data-bar-menu]').click();
  const panelSwitcher = page.getByTestId('top-bar-menu').getByTestId('language-switcher');
  await expect(panelSwitcher).toBeVisible({ timeout: 5000 });
  return panelSwitcher;
}

/**
 * The languages the product claims.
 *
 * The catalogues are checked for parity by a unit test, but a
 * catalogue can be complete and still break at runtime: a missing ICU
 * plural, a key the component reads in one place and not in another. Only
 * English, Polish and Russian were ever rendered in a browser; the others
 * were never seen by anything but a JSON parser.
 */
const LANGUAGES = ['pl', 'en', 'ru', 'de', 'fr', 'es', 'it', 'pt', 'tr', 'uk'];

test.describe('every language is a page', () => {
  for (const locale of LANGUAGES) {
    test(`the landing renders in ${locale}`, async ({ page }) => {
      const errors: string[] = [];
      page.on('pageerror', (error) => errors.push(String(error)));

      await page.goto(`/${locale}/`);

      await expect(page.locator('h1').first()).toBeVisible({ timeout: 15000 });
      await expect(page.locator('html')).toHaveAttribute('lang', locale);

      const heading = (await page.locator('h1').first().textContent()) ?? '';
      expect(heading.trim().length).toBeGreaterThan(0);
      // A key that the catalogue does not carry is printed as the key
      // itself - "landing.hero.title" on the page.
      expect(heading).not.toMatch(/^[a-z]+\.[a-zA-Z.]+$/);
      expect(errors).toEqual([]);
    });
  }
});

test.describe('i18n Locale Routing', () => {
  test('should redirect root to the detected locale @smoke', async ({ page }) => {
    await page.goto('/');

    // The app detects the locale of the browser (next-intl). The context of
    // Playwright asks for English, so the root leads to a locale prefix -
    // which one depends on the language of the browser.
    await expect(page).toHaveURL(/\/(pl|en|ru|de|fr|es|it|pt|tr|uk)(\/|$)/, { timeout: 10000 });
  });

  test.describe('with a Polish browser', () => {
    test.use({ locale: 'pl-PL' });

    test('should redirect root to the default locale /pl/', async ({ page }) => {
      await page.goto('/');

      await expect(page).toHaveURL(/\/pl(\/|$)/, { timeout: 10000 });
    });
  });

  test('should serve content at /en/ when English locale is requested', async ({ page }) => {
    await page.goto('/en/');

    await expect(page).toHaveURL(/\/en(\/|$)/, { timeout: 10000 });
  });

  test('should serve content at /ru/ when Russian locale is requested', async ({ page }) => {
    await page.goto('/ru/');

    await expect(page).toHaveURL(/\/ru(\/|$)/, { timeout: 10000 });
  });
});

test.describe('Language Switcher', () => {
  test('should display language switcher in the page @smoke', async ({ page }) => {
    await page.goto('/pl/');

    // The LanguageSwitcher renders a ghost button with the current locale flag
    const switcherButton = await openLanguageSwitcher(page);
    await expect(switcherButton).toBeVisible({ timeout: 10000 });
  });

  test('should show locale options when language switcher is opened', async ({ page }) => {
    await page.goto('/pl/');

    const switcherButton = await openLanguageSwitcher(page);
    await switcherButton.click();

    // Dropdown should show locale names from localeNames config
    const englishOption = page.getByRole('menuitem', { name: /English/i });
    const russianOption = page.getByRole('menuitem', { name: /Русский/i });

    await expect(englishOption).toBeVisible({ timeout: 5000 });
    await expect(russianOption).toBeVisible({ timeout: 5000 });
  });

  test('should switch to English and update URL', async ({ page }) => {
    await page.goto('/pl/');

    const switcherButton = await openLanguageSwitcher(page);
    await switcherButton.click();

    const englishOption = page.getByRole('menuitem', { name: /English/i });
    await englishOption.click();

    // URL should now contain /en/
    await expect(page).toHaveURL(/\/en(\/|$)/, { timeout: 10000 });
  });

  test('should switch to Russian and update URL', async ({ page }) => {
    await page.goto('/en/');

    const switcherButton = await openLanguageSwitcher(page);
    await switcherButton.click();

    const russianOption = page.getByRole('menuitem', { name: /Русский/i });
    await russianOption.click();

    // URL should now contain /ru/
    await expect(page).toHaveURL(/\/ru(\/|$)/, { timeout: 10000 });
  });

  test('should keep the search of the visitor and leave nothing of the old page', async ({ page }) => {
    await page.goto('/en/search?q=apartment%20in%20Krakow');

    const switcherButton = await openLanguageSwitcher(page);
    await switcherButton.click();
    await page.getByRole('menuitem', { name: /Français/i }).click();

    await expect(page).toHaveURL(/\/fr\/search\?.*Krakow/, { timeout: 15000 });
    await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
    // The strip under the bar belonged to nobody once: it stayed in English,
    // above the bar, after every change of language.
    const strips = page.locator('[data-demo-strip]');
    for (const strip of await strips.all()) await expect(strip).toContainText('démo');
    await expect(page.locator('body')).not.toHaveCSS('pointer-events', 'none');
  });

  test('should display different content after locale switch', async ({ page }) => {
    // Load the Polish page first
    await page.goto('/pl/');

    // Wait for page to be ready and capture a heading
    const pageHeading = page.locator('h1').first();
    await pageHeading.waitFor({ state: 'visible', timeout: 10000 });
    const polishText = await pageHeading.textContent();

    // Switch to English
    const switcherButton = await openLanguageSwitcher(page);
    await switcherButton.click();

    const englishOption = page.getByRole('menuitem', { name: /English/i });
    await englishOption.click();

    // Wait for navigation to complete and content to update
    await expect(page).toHaveURL(/\/en(\/|$)/, { timeout: 10000 });

    // The h1 heading text should have changed (translations differ)
    const englishHeading = page.locator('h1').first();
    await englishHeading.waitFor({ state: 'visible', timeout: 10000 });
    const englishText = await englishHeading.textContent();

    // Content should be different after switching locales
    expect(englishText).not.toBe(polishText);
  });
});

test.describe('Language Switcher on a phone, on the first visit', () => {
  // The suite answers the cookie notice in advance; here nobody has yet.
  test.use({ storageState: { cookies: [], origins: [] }, viewport: { width: 390, height: 664 } });

  test('should be reachable on a phone while the cookie notice is open', async ({ page }) => {
    await page.goto('/en/search');
    await expect(page.getByTestId('cookie-consent')).toBeVisible({ timeout: 15000 });

    // A click fails when another element lies over the button.
    const switcherButton = await openLanguageSwitcher(page);
    await switcherButton.click();
    await page.getByRole('menuitem', { name: /Polski/i }).click();

    await expect(page).toHaveURL(/\/pl\/search/, { timeout: 15000 });
  });
});
