import {
  addPhoto,
  ApiError,
  arrangePhotos,
  becomeAgent,
  createOwnProperty,
  createShortlist,
  deleteOwnProperty,
  deletePhoto,
  exportAddress,
  getShortlist,
  importOwnProperties,
  listOwnProperties,
  listShortlists,
  photoAddress,
  previewSheet,
  reactToSharedProperty,
  sharedPhotoAddress,
  shareShortlist,
  stopSharingShortlist,
  updateOwnProperty,
} from '@/lib/api';
import { readSharedReport, readSharedShortlist } from '@/lib/api/server';

/** What the workspace asks the API for: the address, the method and the body. */

const mockFetch = jest.fn();
global.fetch = mockFetch;

function answers(body: unknown, status = 200): void {
  mockFetch.mockResolvedValue({
    ok: status < 400,
    status,
    headers: new Headers(),
    json: async () => body,
    text: async () => JSON.stringify(body),
  });
}

beforeEach(() => mockFetch.mockReset());

it.each<[string, () => Promise<unknown>, string, string, unknown]>([
  ['becomes an agent', () => becomeAgent(), 'POST', '/profile/become-agent', undefined],
  ['lists', () => listOwnProperties(), 'GET', '/me/properties?offset=0', undefined],
  [
    'searches the next page',
    () => listOwnProperties({ q: 'Długa 5', city: '', min_price: '1' }, 50),
    'GET',
    '/me/properties?offset=50&q=D%C5%82uga+5&min_price=1',
    undefined,
  ],
  [
    'adds',
    () => createOwnProperty({ city: 'Łódź', property_type: 'house', listing_type: 'sale' }),
    'POST',
    '/me/properties',
    { city: 'Łódź', property_type: 'house', listing_type: 'sale' },
  ],
  ['deletes', () => deleteOwnProperty('p/1'), 'DELETE', '/me/properties/p%2F1', undefined],
  [
    'puts photos in order',
    () => arrangePhotos('p1', ['b', 'a']),
    'PUT',
    '/me/properties/p1/photos',
    { ids: ['b', 'a'] },
  ],
  [
    'deletes a photo',
    () => deletePhoto('p1', 'f/1'),
    'DELETE',
    '/me/properties/p1/photos/f%2F1',
    undefined,
  ],
  [
    'corrects',
    () => updateOwnProperty('p/1', { price: 1 }),
    'PATCH',
    '/me/properties/p%2F1',
    { price: 1 },
  ],
  [
    'creates a shortlist',
    () => createShortlist({ name: 'Ewa', property_ids: ['p1'] }),
    'POST',
    '/shortlists',
    { name: 'Ewa', property_ids: ['p1'] },
  ],
  ['lists shortlists', () => listShortlists(), 'GET', '/shortlists', undefined],
  ['opens a shortlist', () => getShortlist('s1'), 'GET', '/shortlists/s1', undefined],
  [
    'answers for the client',
    () => reactToSharedProperty('se/cret', 'i1', true),
    'PUT',
    '/shortlists/shared/se%2Fcret/items/i1',
    { liked: true },
  ],
])('%s', async (_what, call, method, path, body) => {
  answers({ fine: true });

  await expect(call()).resolves.toEqual({ fine: true });

  const [url, request] = mockFetch.mock.calls[0];
  expect(url).toBe(`/api/v1${path}`);
  expect(request.method).toBe(method);
  expect(request.credentials).toBe('include');
  expect(request.body && JSON.parse(request.body)).toEqual(body);
});

const answersOf = { listing_type: 'rent', property_type: '', currency: 'EUR' };
const sent = () => {
  const [url, request] = mockFetch.mock.calls[0];
  expect(request.headers).not.toHaveProperty('Content-Type');
  const { file, ...fields } = Object.fromEntries(request.body);
  return { url, file: file.name, fields };
};

it('sends the sheet with what the agent answered, and lets the browser name the type', async () => {
  answers({ imported: 1 });

  await importOwnProperties(new File(['miasto'], 'oferty.csv'), answersOf);

  expect(sent()).toEqual({
    url: '/api/v1/me/properties/import',
    file: 'oferty.csv',
    fields: { listing_type: 'rent', currency: 'EUR' },
  });
});

it('sends the columns with it, and the wish to change what is here', async () => {
  answers({ imported: 1 });
  const mapping = { 0: 'city', 1: null };

  await importOwnProperties(new File([''], 'a.csv'), { ...answersOf, mapping }, true);

  const { fields } = sent();
  expect(fields).toMatchObject({ update: 'true', mapping: JSON.stringify(mapping) });
});

it('asks what a sheet would bring', async () => {
  answers({ columns: [] });
  await previewSheet(new File([''], 'a.csv'), answersOf);
  expect(sent().url).toBe('/api/v1/me/properties/import/preview');
});

it('sends a photo with its kind', async () => {
  answers({ id: 'f1' });
  await addPhoto('p/1', new File(['x'], 'rzut.png'), 'plan');
  expect(sent()).toEqual({
    url: '/api/v1/me/properties/p%2F1/photos',
    file: 'rzut.png',
    fields: { kind: 'plan' },
  });
});

it('names where the browser finds a picture and a file', () => {
  expect(photoAddress('p1', 'f1')).toBe('/api/v1/me/properties/p1/photos/f1?size=small');
  expect(sharedPhotoAddress('se/cret', 'f1', 'large')).toBe(
    '/api/v1/shortlists/shared/se%2Fcret/photos/f1?size=large'
  );
  expect(exportAddress('zip')).toBe('/api/v1/me/properties/export?format=zip');
});

it('gives the link and takes it back', async () => {
  answers({ share_token: 'secret' });
  await expect(shareShortlist('s1')).resolves.toBe('secret');

  answers(undefined, 204);
  await expect(stopSharingShortlist('s1')).resolves.toBeUndefined();
  expect(mockFetch).toHaveBeenLastCalledWith(
    '/api/v1/shortlists/s1/share',
    expect.objectContaining({ method: 'DELETE' })
  );
});

it('keeps the reason a sheet was refused for', async () => {
  answers({ detail: { code: 'too_many_rows', message: 'The sheet has too many rows' } }, 422);

  const refused = importOwnProperties(new File([''], 'a.csv'), answersOf);

  await expect(refused).rejects.toBeInstanceOf(ApiError);
  await expect(refused).rejects.toMatchObject({ code: 'too_many_rows', status: 422 });
});

describe('what stands behind a link, read on the server', () => {
  it.each([
    [readSharedShortlist, '/shortlists/shared/se%2Fcret'],
    [readSharedReport, '/cma/shared/se%2Fcret'],
  ])('is never kept, and says why there is nothing', async (read, path) => {
    answers({ items: [] });
    await expect(read('se/cret')).resolves.toEqual({ items: [] });
    const [url, request] = mockFetch.mock.calls[0];
    expect(url).toMatch(new RegExp(`${path}$`));
    expect(request.cache).toBe('no-store');

    answers({}, 404);
    await expect(read('gone')).resolves.toBe('missing');
    answers({}, 500);
    await expect(read('x')).resolves.toBe('unreachable');
    mockFetch.mockRejectedValue(new Error('offline'));
    await expect(read('x')).resolves.toBe('unreachable');
  });
});
