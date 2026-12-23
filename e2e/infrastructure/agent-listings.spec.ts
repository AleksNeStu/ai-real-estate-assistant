/**
 * An agent's listings come in, are found, and go out again without a loss.
 *
 * Against the running stack and with no mocked API. The agent writes a listing by
 * hand with photos and a floor plan; brings a spreadsheet whose columns nobody
 * knows by name and says what they hold; finds the right listing at once; takes
 * everything out, deletes it, brings the file back and has what they had. A client
 * sees the photos, and as much of the address as the agent lets them.
 *
 * Run with:
 *   E2E_STACK=true STACK_FRONTEND_URL=... PLAYWRIGHT_BASE_URL=... \
 *   npx playwright test agent-listings --project=desktop-chromium
 */

import { readFile } from 'node:fs/promises';

import { expect, test, type Locator, type Page } from '@playwright/test';

import { looksRight } from './looks-right';

const FRONTEND_URL = process.env.STACK_FRONTEND_URL || 'http://localhost:3082';
const LISTINGS = `${FRONTEND_URL}/api/v1/me/properties?limit=100`;

test.skip(process.env.E2E_STACK !== 'true', 'needs the Docker Compose stack (E2E_STACK=true)');

const RUN = Date.now();
const HAND = `=Dom z ogrodem i bardzo długą nazwą pod lasem ${RUN}`;
const SHEET = [
  'Kennung;Ort;Kosten;Zimmer;Fläche;Verwaltung;Energie',
  `K-1;Łódź;289 000;2;38,5;420;B`,
  `K-2;Łódź;1.250.000;5;140;;`,
  `K-3;Kraków;549000;3;54;650;C`,
  `K-4;;1;1;30;;`,
  `K-5;Lublin;zapytaj;1;30;;`,
].join('\n');
const HOLDS: [string, string][] = [
  ['Kennung', 'Number'],
  ['Ort', 'City'],
  ['Kosten', 'Price'],
  ['Zimmer', 'Rooms'],
  ['Fläche', 'Area, m²'],
  ['Verwaltung', 'Monthly costs'],
  ['Energie', 'Energy class'],
];

/** A picture as a camera would send it, drawn by the browser. */
async function picture(page: Page, name: string, colour: string) {
  const base64 = await page.evaluate((fill) => {
    const canvas = document.createElement('canvas');
    canvas.width = 2400;
    canvas.height = 1600;
    const context = canvas.getContext('2d')!;
    context.fillStyle = fill;
    context.fillRect(0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg').split(',')[1];
  }, colour);
  return { name, mimeType: 'image/jpeg', buffer: Buffer.from(base64, 'base64') };
}

/** Every picture in here was fetched and could be drawn. */
async function drawn(scope: Locator, count: number): Promise<void> {
  const pictures = scope.locator('img');
  await expect(pictures).toHaveCount(count);
  for (const one of await pictures.all()) {
    await one.scrollIntoViewIfNeeded();
    await expect
      .poll(() => one.evaluate((image: HTMLImageElement) => image.complete && image.naturalWidth))
      .toBeGreaterThan(0);
  }
}

/** The listings as the API tells them, without what a new row gets anew. The photos
 * are told apart by what they are and how large: a table has none of them. */
async function everything(page: Page, withPhotos = false): Promise<Record<string, unknown>[]> {
  const { items } = await (await page.request.get(LISTINGS)).json();
  return items.map((item: Record<string, unknown>) => {
    const { id: _id, created_at: _created, updated_at: _updated, photos, ...facts } = item;
    const seen = (photos as Record<string, unknown>[]).map(({ id: _photo, ...photo }) => photo);
    return withPhotos ? { ...facts, photos: seen } : facts;
  });
}

async function chooseSheet(page: Page, name: string, buffer: Buffer): Promise<Locator> {
  await page.getByRole('button', { name: 'Import a spreadsheet' }).click();
  await page.getByLabel('File').setInputFiles({ name, mimeType: 'text/csv', buffer });
  const preview = page.getByTestId('import-preview');
  await expect(preview).toBeVisible();
  return preview;
}

test('listings come in, are found, and go out without a loss', async ({ page, browser }) => {
  test.setTimeout(240_000);
  const listings = page.getByTestId('own-listing');

  await test.step('signs up as an agent', async () => {
    await page.goto(`${FRONTEND_URL}/en/auth/register`);
    await page.getByLabel('Full Name').fill('Anna Agentka');
    await page.getByLabel('Email', { exact: true }).fill(`listings-${RUN}@example.com`);
    await page.getByLabel('Password').fill('Listings2026');
    await page.getByLabel(/I am an estate agent/).check();
    await page.getByLabel(/I agree to the terms/).check();
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByText('No listings yet')).toBeVisible();
  });

  await test.step('writes a listing by hand', async () => {
    await page.getByRole('button', { name: 'Add a listing' }).click();
    const dialog = page.getByRole('dialog');
    await looksRight(page, 'the empty form');
    await dialog.getByLabel('Title').fill(HAND);
    await dialog.getByLabel('Property type').selectOption('House');
    await dialog.getByLabel('Offer', { exact: true }).selectOption('For sale');
    await dialog.getByLabel('Price').fill('1250000.125');
    await dialog.getByLabel('Monthly costs').fill('300');
    await dialog.getByLabel('Rooms').fill('6');
    await dialog.getByLabel('City').fill('Kraków');
    await dialog.getByLabel('Address', { exact: true }).fill('ul. Tajna 17/3');
    await dialog.getByLabel('What a client sees').selectOption('The street, without the number');
    await dialog.getByLabel('Garden').selectOption('Yes');
    await dialog.getByLabel('Garage').selectOption('No');
    await dialog.getByRole('button', { name: 'Today' }).click();
    await dialog.getByLabel('Description').fill('Cisza; las.\n\'=1+1 "cytat"');
    await dialog.getByRole('button', { name: 'Save' }).click();
    await expect(dialog.getByText('Saved. You can add photos now.')).toBeVisible();
  });

  await test.step('gives it photos and a floor plan', async () => {
    const dialog = page.getByRole('dialog');
    await dialog
      .getByLabel('Add photos')
      .setInputFiles([
        await picture(page, 'one.jpg', 'teal'),
        { name: 'notes.txt', mimeType: 'image/jpeg', buffer: Buffer.from('no photo') },
        await picture(page, 'two.jpg', 'maroon'),
      ]);
    await expect(dialog.getByText('notes.txt: not a JPEG, PNG or WebP')).toBeVisible();
    await expect(dialog.getByTestId('listing-photo')).toHaveCount(2);
    await expect(dialog.getByLabel('Add a floor plan')).toBeEnabled();
    await dialog
      .getByLabel('Add a floor plan')
      .setInputFiles(await picture(page, 'plan.jpg', 'white'));
    await expect(dialog.getByTestId('listing-photo')).toHaveCount(3);
    await dialog.getByRole('button', { name: 'Move earlier: Photo 2' }).click();
    await expect(dialog.getByRole('button', { name: 'Move earlier: Photo 2' })).toBeEnabled();
    await drawn(dialog, 3);
    await looksRight(page, 'the form with photos');
    await dialog.getByRole('button', { name: 'Close' }).click();
    await expect(listings).toHaveCount(1);
    await expect(listings.first()).toContainText('3 photos');
    await drawn(listings.first(), 1);
  });

  await test.step('brings a sheet nobody knows the columns of', async () => {
    const preview = await chooseSheet(page, 'liste.csv', Buffer.from(SHEET));
    await expect(preview.getByRole('alert')).toContainText('Choose the column with the city');
    await looksRight(page, 'the columns of the sheet');
    for (const [column, fact] of HOLDS) {
      await preview.getByLabel(`What the column ${column} holds`).selectOption(fact);
    }
    await expect(preview).toContainText('Columns: 7 of 7 understood');
    await expect(preview).toContainText('3 new listings');
    await expect(preview).toContainText('Row 5: City — missing');
    await expect(preview).toContainText('Row 6: Price — cannot be read');
    await looksRight(page, 'the sheet before it comes in');
    await expect(listings).toHaveCount(1);
    await page.getByLabel('The properties are').selectOption('Apartment');
    await page.getByRole('button', { name: 'Import', exact: true }).click();
    const result = page.getByTestId('import-result');
    await expect(result).toContainText('3 listings added');
    await expect(result).toContainText('2 rows were not added');
    await result.getByRole('button', { name: 'Done' }).click();
    await expect(listings).toHaveCount(4);
  });

  await test.step('finds the right one', async () => {
    const search = page.getByRole('search');
    await search.getByRole('searchbox').fill('lodz');
    await search.getByRole('button', { name: 'Search' }).first().click();
    await expect(page.getByText('2 listings', { exact: true })).toBeVisible();
    await search.getByText('Filters', { exact: true }).click();
    await search.getByLabel('Price to').fill('300000');
    await search.getByLabel('Energy class').selectOption('B');
    await looksRight(page, 'the filters');
    await search.getByRole('button', { name: 'Search' }).last().click();
    await expect(listings).toHaveCount(1);
    await expect(listings.first()).toContainText('PLN 289,000');
    await expect(listings.first()).toContainText('monthly costs PLN 420 · energy class B');
    await search.getByRole('button', { name: 'Clear' }).click();
    await expect(listings).toHaveCount(4);
    await search.getByLabel('Photos').selectOption('With photos');
    await search.getByRole('button', { name: 'Search' }).last().click();
    await expect(listings).toHaveCount(1);
    await search.getByRole('button', { name: 'Clear' }).click();
    await expect(listings).toHaveCount(4);
  });

  const link = await test.step('sends it to a client', async () => {
    await page.getByLabel(HAND, { exact: true }).check();
    await page.getByRole('button', { name: 'Create a shortlist' }).click();
    await page.getByLabel('Who is it for?').fill('Pani Ewa');
    await page.getByRole('button', { name: 'Create', exact: true }).click();
    await page.getByRole('button', { name: 'Copy the link' }).click();
    const href = await page.getByTestId('shortlist-link').getAttribute('href');
    await page.getByRole('link', { name: 'Back to the workspace' }).click();
    return href ?? '';
  });

  const phone = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const client = await phone.newPage();

  await test.step('the client sees the photos, and the street without the number', async () => {
    await client.goto(link);
    const flat = client.getByTestId('shared-listing');
    await drawn(flat, 1);
    await expect(flat).toContainText('ul. Tajna, Kraków');
    expect(await client.content()).not.toContain('Tajna 17');
    await looksRight(client, 'the listing of the client');
    await flat.getByRole('button', { name: /All photos \(3\)/ }).click();
    await drawn(client.getByRole('dialog'), 3);
    await expect(client.getByRole('dialog')).toContainText('Floor plan');
    await looksRight(client, 'the photos of the client');
  });

  const before = await everything(page);
  const withPhotos = await everything(page, true);
  expect(before).toHaveLength(4);
  const files: Record<string, Buffer> = {};

  await test.step('takes everything out', async () => {
    await page.getByRole('button', { name: 'Export' }).click();
    await looksRight(page, 'the export');
    for (const name of ['Spreadsheet (XLSX)', 'Table (CSV)', 'Spreadsheet and all photos (ZIP)']) {
      const waiting = page.waitForEvent('download');
      await page.getByRole('link', { name }).click();
      const download = await waiting;
      const form = download.suggestedFilename().split('.').pop()!;
      files[form] = await readFile(await download.path());
    }
    await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
    expect(files.zip.subarray(0, 2).toString()).toBe('PK');
    expect(files.zip.toString('latin1').match(/photos\/[\w-]+\/\d\d(-plan)?\.jpg/g)).toHaveLength(
      6
    );
  });

  await test.step('the same file changes nothing', async () => {
    const preview = await chooseSheet(page, 'listings.xlsx', files.xlsx);
    await expect(preview).toContainText('No new listings · 4 are here already');
    await expect(preview.getByRole('checkbox')).toHaveCount(0);
    await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
  });

  for (const form of ['xlsx', 'csv', 'zip']) {
    await test.step(`deletes everything and brings it back from the ${form}`, async () => {
      for (let left = 4; left > 0; left -= 1) {
        await listings.first().getByRole('button', { name: /^Edit/ }).click();
        await page.getByRole('button', { name: 'Delete the listing' }).click();
        if (left === 4 && form === 'xlsx') await looksRight(page, 'the question before deleting');
        await page.getByRole('button', { name: 'Delete for good' }).click();
        await expect(listings).toHaveCount(left - 1);
      }
      await expect(page.getByText('No listings yet')).toBeVisible();

      await chooseSheet(page, `listings.${form}`, files[form]);
      await page.getByRole('button', { name: 'Import', exact: true }).click();
      const result = page.getByTestId('import-result');
      await expect(result).toContainText('4 listings added');
      if (form === 'zip') await expect(result).toContainText('3 photos came back');
      await page.getByRole('button', { name: 'Done' }).click();
      await expect(listings).toHaveCount(4);
      if (form !== 'zip') return expect(await everything(page)).toEqual(before);
      expect(await everything(page, true)).toEqual(withPhotos);
      await drawn(listings.filter({ hasText: HAND }), 1);
    });
  }

  await test.step('what was deleted is gone for the client as well', async () => {
    await client.reload();
    await expect(client.getByText('There are no listings in this list any more.')).toBeVisible();
    await looksRight(client, 'the page of an empty list');
  });

  await phone.close();
});
