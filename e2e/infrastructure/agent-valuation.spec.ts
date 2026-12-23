/**
 * An agent values a flat from registered sales, and the seller can check every number.
 *
 * Against the running stack and with no mocked API. The sales come from `deeds.sql`:
 * the median of the twenty nearest is known, so the number on the screen is computed
 * here once more from the deeds that are listed.
 *
 * Run with:
 *   psql ... < e2e/infrastructure/deeds.sql
 *   E2E_STACK=true STACK_HAS_DEEDS=true STACK_FRONTEND_URL=... PLAYWRIGHT_BASE_URL=... \
 *   npx playwright test agent-valuation --project=desktop-chromium
 */

import { expect, test, type Page } from '@playwright/test';

import { looksRight } from './looks-right';
import { signUpAsAgent } from './sign-up';

const FRONTEND_URL = process.env.STACK_FRONTEND_URL || 'http://localhost:3082';

test.skip(
  process.env.E2E_STACK !== 'true' || process.env.STACK_HAS_DEEDS !== 'true',
  'needs the Docker Compose stack (E2E_STACK=true) with deeds.sql in it (STACK_HAS_DEEDS=true)'
);

const RUN = Date.now();
const digits = (text: string | null) => Number((text ?? '').replace(/\D/g, ''));

/** What the deeds on the page make of a flat of 60 m²: the middle price per metre. */
async function byHand(page: Page): Promise<number> {
  const lines = await page.getByTestId('used-deed').allTextContents();
  const each = lines
    .map((line) => digits(line.match(/PLN\s*([\d,]+)\s*per m²/)?.[1] ?? null))
    .sort((a, b) => a - b);
  const middle = each.length / 2;
  return ((each[Math.ceil(middle) - 1] + each[Math.floor(middle)]) / 2) * 60;
}

test('a valuation can be checked by whoever has its link', async ({ page, browser }) => {
  test.setTimeout(270_000);
  const estimate = page.getByTestId('estimate');

  await test.step('an agent writes a letterhead', async () => {
    await signUpAsAgent(page, FRONTEND_URL, 'Anna Agentka', `valuation-${RUN}@example.com`);
    await page.getByRole('button', { name: /User menu/ }).click();
    await page.getByRole('menuitem', { name: 'Valuations', exact: true }).click();
    await expect(page.getByText('No valuations yet.')).toBeVisible();
    await looksRight(page, 'the form of a valuation');
    await page.getByRole('button', { name: 'Letterhead' }).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByLabel('Company').fill('Dom i Klucz');
    await looksRight(page, 'the letterhead');
    await dialog.getByRole('button', { name: 'Save' }).click();
    await expect(dialog).toHaveCount(0);
  });

  await test.step('values a flat, and the number follows from the deeds', async () => {
    await page.getByLabel('City').fill('testowo');
    await page.getByLabel('Street').fill('Długa');
    await page.getByLabel('Number').fill('1');
    await page.getByLabel('Area, m²').fill('60');
    await page.getByRole('button', { name: 'Value the flat' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Długa 1, testowo');
    await expect(page.getByTestId('used-deed')).toHaveCount(20);
    expect(Math.abs(digits(await estimate.textContent()) - (await byHand(page)))).toBeLessThan(60);
    await looksRight(page, 'a valuation');
  });

  await test.step('leaves a deed out with a reason, and another takes its place', async () => {
    const before = await estimate.textContent();
    await page.getByRole('button', { name: /^Leave out: DŁUGA 1, / }).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByRole('button', { name: 'Leave out' }).click();
    await expect(dialog, 'nothing is left out in silence').toBeVisible();
    await dialog.getByLabel('Why is it not comparable?').fill('Sprzedaż w rodzinie');
    await looksRight(page, 'the question why');
    await dialog.getByRole('button', { name: 'Leave out' }).click();
    await expect(page.getByTestId('left-out-deed')).toContainText('Sprzedaż w rodzinie');
    await expect(page.getByTestId('used-deed')).toHaveCount(20);
    await expect(estimate).not.toHaveText(before ?? '');
    expect(Math.abs(digits(await estimate.textContent()) - (await byHand(page)))).toBeLessThan(60);
  });

  await test.step('takes the report as a PDF', async () => {
    const paper = await page.getByText('PDF in Polish').getAttribute('href');
    const file = await page.request.get(new URL(paper ?? '', FRONTEND_URL).href);
    expect(file.headers()['content-type']).toBe('application/pdf');
    expect((await file.body()).subarray(0, 5).toString()).toBe('%PDF-');
  });

  await test.step('the seller reads the same without an account, until the link is off', async () => {
    await page.getByRole('button', { name: 'Copy the link' }).click();
    const link = (await page.getByTestId('valuation-link').getAttribute('href')) ?? '';
    const street = await browser.newContext();
    const seller = await street.newPage();
    await seller.goto(link);
    await expect(seller.getByTestId('brand')).toContainText('Dom i Klucz');
    await expect(seller.getByTestId('estimate')).toHaveText((await estimate.textContent()) ?? '');
    await expect(seller.getByTestId('used-deed')).toHaveCount(20);
    await expect(seller.getByTestId('left-out-deed')).toContainText('Sprzedaż w rodzinie');
    await looksRight(seller, 'the report of a seller');
    const paper = await seller.getByText('Download the PDF').getAttribute('href');
    expect((await seller.request.get(new URL(paper ?? '', FRONTEND_URL).href)).status()).toBe(200);

    await page.getByRole('button', { name: 'Take the link back' }).click();
    await expect(page.getByTestId('valuation-link')).toHaveCount(0);
    await seller.reload();
    await expect(seller.getByText('This link does not open a valuation.')).toBeVisible();
    await street.close();
  });

  await test.step('a town without sales gets no number', async () => {
    await page.goto(`${FRONTEND_URL}/en/workspace/valuations`);
    await page.getByLabel('City').fill('Nigdzie');
    await page.getByLabel('Area, m²').fill('60');
    await page.getByRole('button', { name: 'Value the flat' }).click();
    await expect(page.getByText('Not enough data')).toBeVisible();
    await expect(estimate).toHaveCount(0);
  });
});
