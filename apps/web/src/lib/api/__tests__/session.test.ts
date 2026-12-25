import { listOwnProperties, updateOwnProperty } from '@/lib/api';
import { isRenewalDue, noteRenewal, renewSession } from '@/lib/api/client';

/** A session lives for days, and its token for minutes. The browser renews the token. */

const mockFetch = jest.fn();
global.fetch = mockFetch;

const answer = (status: number, body: unknown = {}) => ({
  ok: status < 400,
  status,
  headers: new Headers(),
  json: async () => body,
  text: async () => JSON.stringify(body),
});
const asked = () => mockFetch.mock.calls.map(([url]) => url);
const mark = (value: string) => (document.cookie = `csrf_token=${value}; path=/`);

beforeEach(() => {
  mockFetch.mockReset();
  localStorage.clear();
  mark('mine');
});
afterEach(() => (document.cookie = 'csrf_token=; path=/; max-age=0'));

it('renews a session that ran out, and asks again', async () => {
  mockFetch
    .mockResolvedValueOnce(answer(401))
    .mockImplementationOnce(async () => {
      mark('new');
      return answer(200);
    })
    .mockResolvedValueOnce(answer(200, { id: 'p1' }));

  await expect(updateOwnProperty('p1', { price: 1 })).resolves.toEqual({ id: 'p1' });

  expect(asked()).toEqual([
    '/api/v1/me/properties/p1',
    '/api/v1/auth/refresh',
    '/api/v1/me/properties/p1',
  ]);
  const [, again] = mockFetch.mock.calls[2];
  expect(again).toMatchObject({ method: 'PATCH', body: '{"price":1}' });
  expect(again.headers).toMatchObject({
    'X-CSRF-Token': 'new',
    'Content-Type': 'application/json',
  });
});

it('renews once for all who ask at the same time', async () => {
  let live = false;
  mockFetch.mockImplementation(async (url: string) => {
    if (url.endsWith('/auth/refresh')) live = true;
    return answer(live ? 200 : 401, { items: [] });
  });

  await Promise.all([listOwnProperties(), listOwnProperties(), listOwnProperties()]);

  expect(asked().filter((url) => url.endsWith('/auth/refresh'))).toHaveLength(1);
});

it('asks nobody to renew a session the visitor does not have', async () => {
  document.cookie = 'csrf_token=; path=/; max-age=0';
  mockFetch.mockResolvedValue(answer(401));

  await expect(listOwnProperties()).rejects.toMatchObject({ status: 401 });

  expect(mockFetch).toHaveBeenCalledTimes(1);
});

it('takes a refusal with a fresh session as the answer', async () => {
  noteRenewal();
  mockFetch.mockResolvedValue(answer(401));

  await expect(listOwnProperties()).rejects.toMatchObject({ status: 401 });

  expect(mockFetch).toHaveBeenCalledTimes(1);
});

it('takes no time that passes for a renewal', async () => {
  // Every look at the clock is a millisecond later, as on a busy machine.
  let now = 1_000_000;
  jest.spyOn(Date, 'now').mockImplementation(() => now++);
  mockFetch.mockResolvedValue(answer(401));
  noteRenewal();
  now -= 1;

  await expect(listOwnProperties()).rejects.toMatchObject({ status: 401 });

  expect(mockFetch).toHaveBeenCalledTimes(1);
  jest.restoreAllMocks();
});

it('forgets a session that was ended somewhere else', async () => {
  mockFetch.mockResolvedValue(answer(401));

  await expect(renewSession()).resolves.toBe('ended');

  expect(document.cookie).not.toContain('csrf_token');
});

it('keeps the session when the server is silent', async () => {
  mockFetch.mockRejectedValueOnce(new TypeError('offline')).mockResolvedValueOnce(answer(503));

  await expect(renewSession()).resolves.toBe('unreachable');
  await expect(renewSession()).resolves.toBe('unreachable');

  expect(document.cookie).toContain('csrf_token');
});

it('leaves the renewal to the tab that was first', async () => {
  const request = jest.fn(async (_name: string, turn: () => Promise<unknown>) => {
    // While this tab waited for its turn, another one renewed the session.
    jest.spyOn(Date, 'now').mockReturnValue(Date.now() + 1000);
    noteRenewal();
    return turn();
  });
  Object.assign(navigator, { locks: { request } });

  await expect(renewSession()).resolves.toBe('renewed');

  expect(mockFetch).not.toHaveBeenCalled();
  jest.restoreAllMocks();
  Reflect.deleteProperty(navigator, 'locks');
});

it('is due before the token runs out', () => {
  expect(isRenewalDue()).toBe(true);
  noteRenewal();
  expect(isRenewalDue()).toBe(false);
  const later = Date.now() + 11 * 60_000;
  jest.spyOn(Date, 'now').mockReturnValue(later);
  expect(isRenewalDue()).toBe(true);
  jest.restoreAllMocks();
});
