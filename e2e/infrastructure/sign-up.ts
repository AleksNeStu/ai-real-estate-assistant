import { expect, type APIRequestContext, type Page } from '@playwright/test';

/**
 * New accounts on the running stack.
 *
 * The API lets one address make three accounts a minute, and the tests share an
 * address. Whoever is refused waits and asks again, the way a person would.
 */

export const PASSWORD = 'Workspace2026'; // pragma: allowlist secret - made up for the test

const MINUTE = 60_000;

/** Fill in the form of the sign-up as an agent, and arrive in the workspace. */
export async function signUpAsAgent(page: Page, site: string, name: string, email: string) {
  await page.goto(`${site}/en/auth/register`);
  await page.getByLabel('Full Name').fill(name);
  await page.getByLabel('Email', { exact: true }).fill(email);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByLabel(/I am an estate agent/).check();
  await page.getByLabel(/I agree to the terms/).check();
  await expect(async () => {
    const answer = page.waitForResponse((response) => response.url().endsWith('/auth/register'));
    await page.getByRole('button', { name: 'Create account' }).click();
    expect((await answer).status()).not.toBe(429);
  }).toPass({ timeout: 1.5 * MINUTE, intervals: [10_000] });
  await expect(page).toHaveURL(/\/en\/workspace$/);
}

/** The same without the form. Somebody who has the account already signs in. */
export async function enterAsAgent(
  request: APIRequestContext,
  site: string,
  name: string,
  email: string
) {
  const account = { email, password: PASSWORD };
  const person = { ...account, full_name: name, role: 'agent', consent_given: true };
  await expect(async () => {
    const made = await request.post(`${site}/api/v1/auth/register`, { data: person });
    if (made.status() !== 409) return expect(made.status()).toBe(201);
    const known = await request.post(`${site}/api/v1/auth/login`, { data: account });
    expect(known.status()).toBe(200);
  }).toPass({ timeout: 1.5 * MINUTE, intervals: [10_000] });
}
