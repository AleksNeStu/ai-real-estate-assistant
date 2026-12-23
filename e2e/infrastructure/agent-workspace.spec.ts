/**
 * An agent finds their workspace, and an agency lets them in.
 *
 * Against the running stack and with no mocked API. A new agent opens every page
 * of their workspace from the menu, on a desktop and on a phone, and types no
 * address. Whoever runs the installation opens the agency and sends a link; the
 * agent joins, a colleague sees their listing, and a viewer changes nothing.
 *
 * The stack is started with the address of STACK_OWNER_EMAIL as its administrator.
 *
 * Run with:
 *   E2E_STACK=true STACK_OWNER_EMAIL=... STACK_FRONTEND_URL=... PLAYWRIGHT_BASE_URL=... \
 *   npx playwright test agent-workspace --project=desktop-chromium
 */

import { expect, test, type Page } from '@playwright/test';

import { looksRight } from './looks-right';

const FRONTEND_URL = process.env.STACK_FRONTEND_URL || 'http://localhost:3082';
const API = `${FRONTEND_URL}/api/v1`;

const OWNER = process.env.STACK_OWNER_EMAIL ?? '';

test.skip(
  process.env.E2E_STACK !== 'true' || !OWNER,
  'needs the Docker Compose stack (E2E_STACK=true) and its administrator (STACK_OWNER_EMAIL)'
);

const RUN = Date.now();
const PASSWORD = 'Workspace2026'; // pragma: allowlist secret - made up for the test
const AGENCY = `Dom i Klucz ${RUN}`;
const FLAT = `Mieszkanie na Kazimierzu ${RUN}`;

/** Every line of an agent's menu: its words, its page, and the title of the page. */
const MENU: [string, RegExp, RegExp][] = [
  ['My listings', /\/en\/workspace$/, /^Workspace$/],
  ['Leads', /\/en\/leads$/, /^Leads$/],
  ['Documents', /\/en\/documents$/, /Documents/],
  ['Agent analytics', /\/en\/agent-analytics$/, /^Agent analytics$/],
  ['Agency', /\/en\/workspace\/agency$/, /^Agency$/],
  ['Favorites', /\/en\/favorites$/, /Favorites/],
  ['Saved searches', /\/en\/saved-searches$/, /Saved Searches/i],
  ['Settings', /\/en\/settings$/, /Settings/],
];

/**
 * What the API answers an agent who has just signed up, and the page expects: no
 * public profile, so no inbox, and no team to read the figures of.
 */
const EXPECTED = [
  /^404 .*\/agents\/(inquiries|appointments)/,
  /^403 .*\/agent-analytics\/(top-performers|needs-support)/,
];

async function openMenu(page: Page): Promise<void> {
  await page.getByRole('button', { name: /User menu/ }).click();
  await expect(page.getByRole('menu')).toBeVisible();
}

test('an agent opens every page from the menu and joins an agency', async ({ page, browser }) => {
  test.setTimeout(240_000);
  const refused: string[] = [];
  page.on('response', (response) => {
    const line = `${response.status()} ${response.url()}`;
    if (response.status() >= 400 && response.url().includes('/api/')) refused.push(line);
  });

  await test.step('signs up as an agent', async () => {
    await page.goto(`${FRONTEND_URL}/en/auth/register`);
    await page.getByLabel('Full Name').fill('Anna Agentka');
    await page.getByLabel('Email', { exact: true }).fill(`anna-${RUN}@example.com`);
    await page.getByLabel('Password').fill(PASSWORD);
    await page.getByLabel(/I am an estate agent/).check();
    await page.getByLabel(/I agree to the terms/).check();
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page).toHaveURL(/\/en\/workspace$/);
    refused.length = 0;
  });

  await test.step('opens every page of the workspace from the menu', async () => {
    await openMenu(page);
    await looksRight(page, 'the menu');
    await expect(page.getByRole('menuitem')).toHaveCount(MENU.length + 1);
    await page.keyboard.press('Escape');

    for (const [line, address, title] of MENU) {
      await test.step(line, async () => {
        await openMenu(page);
        await page.getByRole('menuitem', { name: line, exact: true }).click();
        await expect(page).toHaveURL(address);
        await expect(page.getByRole('heading', { level: 1 })).toHaveText(title);
        await expect(page.getByRole('menu')).toHaveCount(0);
        await page.waitForLoadState('networkidle');
        await looksRight(page, line);
      });
    }
    expect(refused.filter((line) => !EXPECTED.some((known) => known.test(line)))).toEqual([]);
  });

  await test.step('does the same on a phone', async () => {
    await page.setViewportSize({ width: 320, height: 568 });
    for (const [line, address] of MENU) {
      await openMenu(page);
      await page.getByRole('menuitem', { name: line, exact: true }).click();
      await expect(page).toHaveURL(address);
    }
    await page.setViewportSize({ width: 1280, height: 800 });
  });

  await test.step('brings a listing', async () => {
    await openMenu(page);
    await page.getByRole('menuitem', { name: 'My listings' }).click();
    await page.getByRole('button', { name: 'Import a spreadsheet' }).click();
    const sheet = `Tytuł;Miasto;Cena\n${FLAT};Kraków;700000\n`;
    await page
      .getByLabel('File')
      .setInputFiles({ name: 'oferty.csv', mimeType: 'text/csv', buffer: Buffer.from(sheet) });
    await page.getByRole('button', { name: 'Import', exact: true }).click();
    await page.getByRole('button', { name: 'Done' }).click();
    await expect(page.getByTestId('own-listing')).toHaveCount(1);
  });

  // Whoever runs the installation, at a computer of their own.
  const office = await browser.newContext();
  const owner = await office.newPage();

  const link = await test.step('the owner opens the agency and makes a link', async () => {
    const account = { email: OWNER, password: PASSWORD };
    const signedUp = await office.request.post(`${API}/auth/register`, {
      data: { ...account, full_name: 'Olga Owner', role: 'agent', consent_given: true },
    });
    // A second attempt of this test finds the account of the first one.
    if (!signedUp.ok()) {
      expect((await office.request.post(`${API}/auth/login`, { data: account })).ok()).toBe(true);
    }
    await owner.goto(`${FRONTEND_URL}/en/workspace/agency`);
    const heading = owner.getByRole('heading', { level: 1 });
    await expect(heading).toBeVisible();
    if ((await heading.textContent()) !== 'Agency') {
      await owner.getByRole('button', { name: 'Close the agency' }).click();
      await owner.getByRole('dialog').getByRole('button', { name: 'Close the agency' }).click();
    }
    await owner.getByLabel('Name of the agency').fill(AGENCY);
    await looksRight(owner, 'the form of the agency');
    await owner.getByRole('button', { name: 'Open the agency' }).click();
    await expect(heading).toHaveText(AGENCY);
    await owner.getByRole('button', { name: 'Create a link' }).click();
    await expect(owner.getByTestId('agency-link')).toBeVisible();
    await looksRight(owner, 'the agency of the owner');
    return (await owner.getByTestId('agency-link').textContent())?.trim() ?? '';
  });
  expect(link).toMatch(/\/en\/workspace\/join\/[\w-]{40,}$/);

  await test.step('nobody sees a colleague before the link is accepted', async () => {
    await expect(owner.getByTestId('colleague-listing')).toHaveCount(0);
    await expect(owner.getByTestId('agency-member')).toHaveCount(1);
  });

  await test.step('somebody without an account is asked to sign in and comes back', async () => {
    const street = await browser.newContext();
    const visitor = await street.newPage();
    await visitor.goto(link);
    const signIn = visitor.locator('#main-content a[href*="/auth/login?redirect="]').first();
    await expect(signIn).toHaveAttribute('href', new RegExp(encodeURIComponent('/en/workspace/join/')));
    await street.close();
  });

  await test.step('the agent reads what the link does, and joins', async () => {
    await page.goto(link);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(`Join ${AGENCY}`);
    await expect(page.getByText(/Your colleagues will see your listings/)).toBeVisible();
    await looksRight(page, 'the invitation');
    await page.getByRole('button', { name: 'Join the agency' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(AGENCY);
    await expect(page.getByTestId('agency-member')).toHaveCount(2);
    await expect(page.getByText(OWNER)).toHaveCount(0);
    await looksRight(page, 'the agency of an agent');

    await page.goto(link);
    await expect(page.getByText('This link does not work any more')).toBeVisible();
  });

  await test.step('the owner sees the listing and makes the agent a viewer', async () => {
    await owner.reload();
    await expect(owner.getByTestId('colleague-listing')).toContainText(FLAT);
    await expect(owner.getByTestId('colleague-listing')).toContainText('Anna Agentka');
    const role = owner.getByLabel('Role: Anna Agentka');
    await role.selectOption('viewer');
    await expect(role).toBeEnabled();
    await expect(role).toHaveValue('viewer');
    await looksRight(owner, 'the agency with a colleague');
  });

  await test.step('a viewer reads and changes nothing, and can always leave', async () => {
    await page.goto(`${FRONTEND_URL}/en/workspace`);
    await expect(page.getByText(/You are a viewer in your agency/)).toBeVisible();
    await expect(page.getByTestId('own-listing')).toContainText(FLAT);
    await expect(page.getByRole('button', { name: 'Import a spreadsheet' })).toHaveCount(0);
    await looksRight(page, 'the desk of a viewer');

    await openMenu(page);
    await page.getByRole('menuitem', { name: 'Agency' }).click();
    await page.getByRole('button', { name: 'Leave' }).click();
    await looksRight(page, 'the question before leaving');
    await page.getByRole('dialog').getByRole('button', { name: 'Leave' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Agency');
    await page.goto(`${FRONTEND_URL}/en/workspace`);
    await expect(page.getByRole('button', { name: 'Import a spreadsheet' })).toBeVisible();
    await expect(page.getByTestId('own-listing')).toHaveCount(1);
  });

  await test.step('the last owner stays one until they close the agency', async () => {
    await owner.reload();
    await owner.getByLabel('Role: Olga Owner').selectOption('agent');
    await expect(owner.locator('#main-content').getByRole('alert')).toContainText(
      'The agency needs an owner'
    );
    await owner.getByRole('button', { name: 'Close the agency' }).click();
    await owner.getByRole('dialog').getByRole('button', { name: 'Close the agency' }).click();
    await expect(owner.getByLabel('Name of the agency')).toBeVisible();
  });

  await office.close();
});
