import {
  ApiError,
  becomeAgent,
  createShortlist,
  getShortlist,
  importOwnProperties,
  listOwnProperties,
  listShortlists,
  reactToSharedProperty,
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
    () => listOwnProperties('Długa 5', 50),
    'GET',
    '/me/properties?offset=50&q=D%C5%82uga+5',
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

it('sends the sheet with the two answers of the agent, and lets the browser name the type', async () => {
  answers({ imported: 1, already_there: 0, errors: [], ignored_columns: [] });
  const file = new File(['miasto'], 'oferty.csv');

  expect((await importOwnProperties(file, 'rent', 'EUR')).imported).toBe(1);

  const [url, request] = mockFetch.mock.calls[0];
  expect(url).toBe('/api/v1/me/properties/import');
  expect(request.headers).not.toHaveProperty('Content-Type');
  expect(request.body.get('file').name).toBe('oferty.csv');
  expect([request.body.get('listing_type'), request.body.get('currency')]).toEqual(['rent', 'EUR']);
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

  const refused = importOwnProperties(new File([''], 'a.csv'), 'sale', 'PLN');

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
