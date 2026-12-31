/** @jest-environment node */
import { fetchServerValuation } from '../server';

const answers = (status: number, body: unknown = {}) =>
  jest.fn(async () => new Response(JSON.stringify(body), { status }));

afterEach(() => jest.restoreAllMocks());

it.each([404, 422])('reads %s as a place with nothing to compare', async (status) => {
  global.fetch = answers(status) as never;
  expect(await fetchServerValuation({ city: `Empty ${status}` } as never)).toBeNull();
});

it.each([401, 429, 500])('does not call %s an empty market, and asks again', async (status) => {
  const subject = { city: `Broken ${status}` } as never;
  global.fetch = answers(status) as never;
  await expect(fetchServerValuation(subject)).rejects.toThrow(String(status));
  global.fetch = answers(200, { estimated_value: 5 }) as never;
  expect(await fetchServerValuation(subject)).toEqual({ estimated_value: 5 });
});
