/**
 * A visitor writes to an agent, and nobody is forgotten.
 *
 * Against the running stack and with no mocked API. A visitor sends a message and
 * asks for a viewing from the public page of an agent. Both are on the agent's
 * list for today, on one card. The agent answers, and the answer cannot be saved
 * without a next step and its day.
 *
 * Run with:
 *   E2E_STACK=true STACK_FRONTEND_URL=... PLAYWRIGHT_BASE_URL=... \
 *   npx playwright test agent-clients --project=desktop-chromium
 */

import { expect, test } from '@playwright/test';

import { looksRight } from './looks-right';
import { signUpAsAgent } from './sign-up';

const FRONTEND_URL = process.env.STACK_FRONTEND_URL || 'http://localhost:3082';
const API = `${FRONTEND_URL}/api/v1`;

test.skip(process.env.E2E_STACK !== 'true', 'needs the Docker Compose stack (E2E_STACK=true)');

const RUN = Date.now();
const VISITOR = `jan-${RUN}@example.com`;

test('a visitor writes to an agent and is on the list until something is planned', async ({
  page,
  browser,
  request,
}) => {
  test.setTimeout(270_000);
  const waiting = page.getByTestId('today-client');

  await test.step('an agent has a page and nobody to answer', async () => {
    await signUpAsAgent(page, FRONTEND_URL, 'Anna Agentka', `clients-${RUN}@example.com`);
    await page.getByRole('button', { name: /User menu/ }).click();
    await page.getByRole('menuitem', { name: 'Today', exact: true }).click();
    await expect(page.getByText('Nothing waits for you today')).toBeVisible();
    await looksRight(page, 'an empty day');
  });

  await test.step('a visitor writes and asks for a viewing', async () => {
    const mark = (await page.context().cookies()).find(({ name }) => name === 'csrf_token');
    const made = await page.request.post(`${API}/agents/profile`, {
      headers: { 'X-CSRF-Token': mark?.value ?? '' },
      data: { agency_name: 'Dom i Klucz' },
    });
    expect(made.status()).toBe(201);
    const { id } = await made.json();
    const wrote = await request.post(`${API}/agents/${id}/contact`, {
      data: { name: 'Jan Nowak', email: VISITOR, phone: '+48 600 100 200', message: 'Is it still free?' },
    });
    expect(wrote.status()).toBe(201);
    const asked = await request.post(`${API}/agents/${id}/schedule-viewing`, {
      data: {
        property_id: 'not-in-the-catalogue',
        proposed_datetime: new Date(Date.now() + 3 * 24 * 60 * 60 * 1000).toISOString(),
        client_name: 'Jan',
        client_email: VISITOR.toUpperCase().replace('EXAMPLE.COM', 'example.com'),
        notes: 'After work, please',
      },
    });
    expect(asked.status()).toBe(201);
  });

  await test.step('both are on the list, on one line', async () => {
    await page.reload();
    await expect(waiting).toHaveCount(1);
    await expect(waiting).toContainText('Jan Nowak');
    await expect(waiting).toContainText('Is it still free?');
    await expect(waiting).toContainText('After work, please');
    await looksRight(page, 'the list for today');
  });

  await test.step('the viewing is confirmed', async () => {
    await waiting.getByRole('button', { name: /^Confirm/ }).click();
    await expect(waiting.getByRole('button', { name: /^Confirm/ })).toHaveCount(0);
    await expect(waiting).toContainText('Is it still free?');
  });

  await test.step('the answer is a draft, and needs a next step', async () => {
    await waiting.getByRole('button', { name: 'Answer: Jan Nowak' }).click();
    const dialog = page.getByRole('dialog');
    const text = dialog.getByLabel('Your answer');
    await expect(text).toHaveValue(/^Hello Jan Nowak,[^]*Anna Agentka$/);
    await looksRight(page, 'the answer');
    await text.fill('Yes, it is. See you on Saturday.');
    await dialog.getByRole('button', { name: /^Answered/ }).click();
    await expect(dialog, 'nothing is saved without a next step').toBeVisible();
    await dialog.getByLabel('Next step').fill('Show the flat');
    await dialog.getByRole('button', { name: /^Answered/ }).click();
    await expect(page.getByText('Nothing waits for you today')).toBeVisible();
    await expect(page.getByText(/The next step is planned for/)).toBeVisible();
  });

  await test.step('the card remembers all of it', async () => {
    await page.getByRole('button', { name: /User menu/ }).click();
    await page.getByRole('menuitem', { name: 'Clients', exact: true }).click();
    await expect(page.getByTestId('client')).toHaveCount(1);
    await looksRight(page, 'the clients');
    await page.getByTestId('client').click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Jan Nowak');
    await expect(page.getByTestId('next-step')).toContainText('Show the flat');
    await expect(page.getByTestId('note')).toContainText('Yes, it is. See you on Saturday.');
    await page.getByLabel('Note', { exact: true }).fill('Has a dog');
    await page.getByRole('button', { name: 'Add the note' }).click();
    await expect(page.getByTestId('note')).toHaveCount(2);
    await looksRight(page, 'the card of a client');
  });

  await test.step('what fits the client is found, sent and answered', async () => {
    const mark = (await page.context().cookies()).find(({ name }) => name === 'csrf_token');
    const flat = { property_type: 'apartment', listing_type: 'sale', city: 'Kraków', currency: 'PLN' };
    for (const facts of [
      { ...flat, title: 'Fits', price: 600_000, rooms: 3, has_elevator: true },
      { ...flat, title: 'A little dear', price: 690_000, rooms: 3, has_elevator: true },
      { ...flat, title: 'Far too dear', price: 990_000, rooms: 3, has_elevator: true },
    ]) {
      const made = await page.request.post(`${API}/me/properties`, {
        headers: { 'X-CSRF-Token': mark?.value ?? '' },
        data: facts,
      });
      expect(made.status()).toBe(201);
    }
    await page.getByRole('button', { name: 'Say what they look for' }).click();
    const dialog = page.getByRole('dialog');
    await looksRight(page, 'the form of what they look for');
    await dialog.getByLabel('Price up to').fill('650000');
    await dialog.getByLabel('Cities').fill('krakow');
    await dialog.getByLabel('Elevator').selectOption('must');
    await dialog.getByRole('button', { name: 'Save and find' }).click();
    await expect(page.getByTestId('match')).toHaveCount(1);
    await expect(page.getByTestId('match')).toContainText('Fits');
    await expect(page.getByTestId('near-match')).toHaveCount(1);
    await expect(page.getByTestId('near-match')).toContainText(/40,000.*over the limit/);
    await looksRight(page, 'the matches');

    await page.getByRole('checkbox', { name: 'Fits' }).check();
    await page.getByRole('button', { name: 'Create a shortlist' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Jan Nowak');
    await page.getByRole('button', { name: 'Copy the link' }).click();
    const link = await page.getByTestId('shortlist-link').getAttribute('href');
    const street = await browser.newContext();
    const visitor = await street.newPage();
    await visitor.goto(link ?? '');
    await visitor.getByRole('button', { name: /I like it/ }).click();
    await expect(visitor.getByRole('button', { name: /I like it/ })).toHaveAttribute(
      'aria-pressed',
      'true'
    );
    await street.close();

    await page.goto(`${FRONTEND_URL}/en/workspace/today`);
    await expect(waiting).toContainText('Likes 1 listing you sent');
    await looksRight(page, 'a yes on the list for today');
    await waiting.getByRole('button', { name: /^Done, plan/ }).click();
    await page.getByRole('dialog').getByLabel('Next step').fill('Prepare the offer');
    await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click();
    await expect(page.getByText('Nothing waits for you today')).toBeVisible();
  });

  await test.step('a client is added by hand', async () => {
    await page.goto(`${FRONTEND_URL}/en/workspace/clients`);
    await page.getByRole('button', { name: 'Add a client' }).click();
    const dialog = page.getByRole('dialog');
    await looksRight(page, 'the form of a client');
    await dialog.getByLabel('Name').fill('Żaneta Łoś');
    await dialog.getByLabel('Next step').fill('Call about the loan');
    await dialog.getByRole('button', { name: 'Save' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Żaneta Łoś');
    await page.goto(`${FRONTEND_URL}/en/workspace/clients`);
    await expect(page.getByTestId('client')).toHaveCount(2);
    await page.getByLabel('Name, e-mail or phone').fill('zaneta los');
    await page.getByRole('button', { name: 'Find' }).click();
    await expect(page.getByTestId('client')).toHaveCount(1);
  });

  await test.step('a deleted client is gone with what they sent', async () => {
    await page.goto(`${FRONTEND_URL}/en/workspace/clients`);
    await page.getByTestId('client').filter({ hasText: 'Jan Nowak' }).click();
    await page.getByRole('button', { name: 'Delete the client' }).click();
    await looksRight(page, 'the question before deleting');
    await page.getByRole('dialog').getByRole('button', { name: 'Delete the client' }).click();
    await expect(page.getByTestId('client')).toHaveCount(1);
    const left = await page.request.get(`${API}/agents/inquiries`);
    expect((await left.json()).total).toBe(0);
  });
});
