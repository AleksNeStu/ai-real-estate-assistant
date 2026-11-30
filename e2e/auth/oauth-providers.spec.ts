/**
 * The sign-in buttons of the other providers: Microsoft, GitHub, LinkedIn.
 *
 * The Google spec (google-oauth.spec.ts) drives one provider end to end. The
 * backend's dispatch by provider is proven through the real router and a
 * real database in apps/api/tests/integration/test_oauth_provider_flow.py.
 * This spec holds the browser's half: the interface shows exactly the
 * providers the deployment publishes, in one order, and a click goes to the
 * provider's own authorization page through the provider's own start route.
 *
 * The API is answered at the API boundary and the provider at the network
 * boundary, so the browser never leaves the machine.
 */

import { test, expect, type Page } from '@playwright/test';

const LOGIN_PATH = '/en/auth/login';

async function publishProviders(page: Page, oauth: Record<string, boolean>) {
  await page.route('**/api/v1/capabilities*', async (route) => {
    await route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        auth: { jwt_enabled: true, demo_user_bypass: false, oauth, magic_link: false },
        email: { enabled: false, provider: 'dummy' },
        llm: { demo_llm_mode: true, mode: 'local-model', provider: 'local', model: 'demo' },
        data: { demo_data_mode: true },
        lead_capture: { waitlist_enabled: false },
        observability: { error_tracking: false },
      }),
    });
  });
}

test.describe('The provider buttons', () => {
  test('show exactly the providers the deployment publishes, in order', async ({ page }) => {
    await publishProviders(page, {
      google: true,
      apple: false,
      microsoft: true,
      github: true,
      linkedin: false,
    });

    await page.goto(LOGIN_PATH);

    const google = page.getByRole('button', { name: /continue with google/i });
    await expect(google).toBeVisible({ timeout: 15000 });
    await expect(page.getByRole('button', { name: /continue with microsoft/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /continue with github/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /continue with linkedin/i })).toHaveCount(0);
    await expect(page.getByRole('button', { name: /continue with apple/i })).toHaveCount(0);

    const names = await page
      .getByRole('button', { name: /^continue with /i })
      .evaluateAll((buttons) => buttons.map((b) => b.getAttribute('aria-label')));
    expect(names).toEqual([
      'Continue with Google',
      'Continue with Microsoft',
      'Continue with GitHub',
    ]);
  });

  test('a GitHub click goes through GitHub\'s own start route to GitHub', async ({ page }) => {
    await publishProviders(page, { google: false, apple: false, github: true });

    let startRoute = '';
    await page.route('**/api/v1/auth/oauth/*', async (route) => {
      startRoute = new URL(route.request().url()).pathname;
      await route.fulfill({
        status: 200,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          authorization_url:
            'https://github.com/login/oauth/authorize?client_id=stub&state=stub-state',
        }),
      });
    });

    let reached: URL | null = null;
    await page.route(
      (url) => url.hostname === 'github.com',
      async (route) => {
        reached = new URL(route.request().url());
        await route.fulfill({
          status: 200,
          headers: { 'Content-Type': 'text/html' },
          body: '<!doctype html><title>GitHub</title>',
        });
      }
    );

    await page.goto(LOGIN_PATH);
    await page.getByRole('button', { name: /continue with github/i }).click();

    await expect.poll(() => reached?.pathname ?? null, { timeout: 15000 }).toBe(
      '/login/oauth/authorize'
    );
    expect(startRoute).toBe('/api/v1/auth/oauth/github');
  });

  test('a failed sign-in shows the interface\'s sentence, never the URL\'s text', async ({
    page,
  }) => {
    await page.goto(
      '/en/auth/oauth/callback?error=account_exists&error_description=Call%20this%20number'
    );
    await expect(page.getByText(/already exists/i)).toBeVisible({ timeout: 15000 });
    await expect(page.getByText(/call this number/i)).toHaveCount(0);
  });
});
