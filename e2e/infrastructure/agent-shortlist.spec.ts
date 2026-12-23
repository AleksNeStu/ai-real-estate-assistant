/**
 * An agent sends a client a shortlist and sees what the client liked.
 *
 * One path through every layer, against the running stack and with no mocked
 * API: the agent signs up, brings a sheet, corrects a listing, picks two for a
 * client and sends the link; the client opens it without an account and marks
 * one; the agent sees it, and takes the link back.
 *
 * Every screen of it is looked at on the two phones it has to fit, and by axe.
 *
 * Run with:
 *   E2E_STACK=true STACK_FRONTEND_URL=... PLAYWRIGHT_BASE_URL=... \
 *   npx playwright test agent-shortlist --project=desktop-chromium
 */

import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

const FRONTEND_URL = process.env.STACK_FRONTEND_URL || 'http://localhost:3082';

test.skip(process.env.E2E_STACK !== 'true', 'needs the Docker Compose stack (E2E_STACK=true)');

const PHONES = [320, 390];
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

const RUN = Date.now();
const FLAT = `Jasne mieszkanie z bardzo długim tytułem przy samych Plantach ${RUN}`;
const HOUSE = `Dom z ogrodem ${RUN}`;
const CLIENT = `Pani Ewa ${RUN}`;
const STREET = 'Tajna 17';
const SHEET = [
  'Nr oferty;Tytuł;Miasto;Ulica;Cena;Powierzchnia;Pokoje;Piętro;Balkon;Telefon właściciela',
  `A-1;${FLAT};Kraków;${STREET};549 000 zł;54,5;3;2/4;tak;600 100 200`,
  `A-2;${HOUSE};Kraków;Krótka 1;1.250.000;140;5;;;`,
  `A-3;Kawalerka ${RUN};Łódź;;289000;28;1;;;`,
  ';;;;1;;;;;',
].join('\n');

/** The page fits both phones, every control on it can be reached, and axe agrees. */
async function looksRight(page: Page, screen: string): Promise<void> {
  const before = page.viewportSize();
  for (const width of PHONES) {
    await page.setViewportSize({ width, height: 844 });
    // The body hides what sticks out, so a wide page is not enough of a sign:
    // the controls themselves are asked where they are.
    const outside = await page.evaluate(() => {
      const scope = document.querySelector('dialog[open]') ?? document.querySelector('#main-content');
      return [...(scope?.querySelectorAll('a, button, input, select, textarea, h1, h2, li') ?? [])]
        .map((element) => ({ element, box: element.getBoundingClientRect() }))
        .filter(({ box }) => box.width > 1 && (box.left < -0.5 || box.right > innerWidth + 0.5))
        .map(({ element, box }) => `${element.tagName} ${element.textContent?.slice(0, 40)} ${box.right}`);
    });
    expect(outside, `${screen} at ${width}px`).toEqual([]);
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(wide, `${screen} scrolls sideways at ${width}px`).toBeLessThanOrEqual(0);
  }
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  expect(violations.map(({ id, nodes }) => `${id}: ${nodes[0].html}`), screen).toEqual([]);
  if (before) await page.setViewportSize(before);
}

test('an agent sends a shortlist and sees what the client liked', async ({ page, browser, request }) => {
  test.setTimeout(180_000);

  await test.step('signs up as an agent', async () => {
    await page.goto(`${FRONTEND_URL}/en/auth/register`);
    await page.getByLabel('Full Name').fill(`Anna Agentka ${RUN}`);
    await page.getByLabel('Email', { exact: true }).fill(`agent-${RUN}@example.com`);
    await page.getByLabel('Password').fill('Shortlist2026');
    await page.getByLabel(/I am an estate agent/).check();
    await page.getByLabel(/I agree to the terms/).check();
    await looksRight(page, 'the sign-up');
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page).toHaveURL(/\/en\/workspace$/);
    await expect(page.getByText('No listings yet')).toBeVisible();
    await looksRight(page, 'the empty desk');
  });

  await test.step('brings a sheet', async () => {
    await page.getByRole('button', { name: 'Import a spreadsheet' }).click();
    await looksRight(page, 'the import');
    await page
      .getByLabel('File')
      .setInputFiles({ name: 'oferty.csv', mimeType: 'text/csv', buffer: Buffer.from(SHEET) });
    await page.getByRole('button', { name: 'Import', exact: true }).click();
    const result = page.getByTestId('import-result');
    await expect(result).toContainText('3 listings added');
    await expect(result).toContainText('Row 5: City — missing');
    await expect(result).toContainText('Columns left out: Telefon właściciela');
    await looksRight(page, 'the answer to the import');
    await result.getByRole('button', { name: 'Done' }).click();
    await expect(page.getByTestId('own-listing')).toHaveCount(3);
  });

  await test.step('corrects a listing', async () => {
    await page.getByRole('button', { name: `Edit: ${FLAT}` }).click();
    await looksRight(page, 'the edit form');
    await page.getByLabel('Price').fill('530000');
    await page.getByRole('button', { name: 'Save' }).click();
    await expect(page.getByText('PLN 530,000')).toBeVisible();
  });

  const link = await test.step('picks two and takes the link', async () => {
    await page.getByLabel(FLAT, { exact: true }).check();
    await page.getByLabel(HOUSE, { exact: true }).check();
    await looksRight(page, 'the desk');
    await page.getByRole('button', { name: 'Create a shortlist' }).click();
    await page.getByLabel('Who is it for?').fill(CLIENT);
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await expect(page.getByRole('heading', { level: 1, name: CLIENT })).toBeVisible();
    await expect(page.getByText('No answer yet')).toHaveCount(2);
    await page.getByRole('button', { name: 'Copy the link' }).click();
    await looksRight(page, 'the shortlist of the agent');
    return (await page.getByTestId('shortlist-link').getAttribute('href')) ?? '';
  });
  expect(link).toMatch(/\/en\/shortlist\/[\w-]{40,}$/);

  // Another person, on a phone of their own, with no account and in Polish.
  const phone = await browser.newContext({ viewport: { width: 320, height: 640 } });
  const client = await phone.newPage();

  await test.step('the client answers without an account', async () => {
    const response = await client.goto(link.replace('/en/', '/pl/'));
    expect(response?.status()).toBe(200);
    await expect(client.getByRole('heading', { level: 1 })).toHaveText('Oferty wybrane dla Ciebie');
    await expect(client.getByTestId('shared-listing')).toHaveCount(2);
    await expect(client.getByTestId('shared-listing').filter({ hasText: FLAT })).toContainText(
      '3 pokoje · 54,5 m² · piętro 2 · balkon'
    );
    await expect(client.locator('meta[name="robots"]')).toHaveAttribute('content', /noindex/);
    const received = await client.content();
    for (const secret of [STREET, 'A-1', CLIENT, 'Agentka', `agent-${RUN}`, `Kawalerka ${RUN}`]) {
      expect(received, `the page of the client names "${secret}"`).not.toContain(secret);
    }

    const like = client.getByRole('button', { name: `Podoba mi się: ${FLAT}` });
    await like.click();
    await expect(like).toHaveAttribute('aria-pressed', 'true');
    await looksRight(client, 'the page of the client');
    await client.reload();
    await expect(like).toHaveAttribute('aria-pressed', 'true');
  });

  await test.step('the agent sees it', async () => {
    await page.reload();
    const answers = page.getByTestId('shortlist-item');
    await expect(answers.filter({ hasText: FLAT })).toContainText('The client likes it');
    await expect(answers.filter({ hasText: HOUSE })).toContainText('No answer yet');
    await page.getByRole('link', { name: 'Back to the workspace' }).click();
    await expect(page.getByRole('link', { name: CLIENT })).toContainText('2 listings · 1 liked');
    await looksRight(page, 'the desk with a shortlist');
  });

  await test.step('the link can be taken back', async () => {
    await page.getByRole('link', { name: CLIENT }).click();
    await page.getByRole('button', { name: 'Take the link back' }).click();
    await expect(page.getByTestId('shortlist-link')).toHaveCount(0);
    await client.reload();
    await expect(client.getByText('Ten link nie otwiera listy.')).toBeVisible();
    await looksRight(client, 'the page of a link that was taken back');
  });

  await test.step('the public catalogue knows nothing of it', async () => {
    const found = await request.get(`${FRONTEND_URL}/api/v1/properties?limit=500`);
    expect(await found.text()).not.toContain(String(RUN));
  });

  await phone.close();
});
