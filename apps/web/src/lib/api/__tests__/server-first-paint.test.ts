/** @jest-environment node */
import { fetchServerOfficialPrices, readServerProperty } from '../server';

const json = (body: unknown, status = 200) =>
  ({ ok: status < 400, status, json: async () => body }) as unknown as Response;

describe('the server reads of a page', () => {
  const original = global.fetch;
  afterEach(() => {
    global.fetch = original;
  });

  it('tells a listing that is not there from a catalogue that did not answer', async () => {
    global.fetch = jest.fn(async () => json({}, 404)) as unknown as typeof fetch;
    expect(await readServerProperty('nope')).toEqual({ status: 'missing' });

    global.fetch = jest.fn(async () => json({}, 503)) as unknown as typeof fetch;
    expect(await readServerProperty('x')).toEqual({ status: 'unreachable' });

    global.fetch = jest.fn(async () => {
      throw new Error('down');
    }) as unknown as typeof fetch;
    expect(await readServerProperty('x')).toEqual({ status: 'unreachable' });
  });

  it('orders the official prices and leaves out a city without a median', async () => {
    const medians: Record<string, number | null> = { a: 100, b: 300, c: null };
    global.fetch = jest.fn(async (url: string) =>
      url.endsWith('/places')
        ? json({ places: Object.keys(medians).map((slug) => ({ slug })) })
        : json({
            slug: url.at(-1),
            median_price_per_sqm: medians[url.at(-1) as string],
            sample_size: 500,
          })
    ) as unknown as typeof fetch;
    const prices = await fetchServerOfficialPrices();
    expect(prices?.map((place) => place.slug)).toEqual(['b', 'a']);
  });

  it('does not compare a city on a sale or two', async () => {
    global.fetch = jest.fn(async (url: string) =>
      url.endsWith('/places')
        ? json({ places: [{ slug: 'big' }, { slug: 'thin' }] })
        : json({
            slug: url.split('/').pop(),
            median_price_per_sqm: 6248,
            sample_size: url.endsWith('/thin') ? 2 : 5000,
          })
    ) as unknown as typeof fetch;
    expect((await fetchServerOfficialPrices())?.map((place) => place.slug)).toEqual(['big']);
  });

  it('does not keep a page waiting for a register that is still measuring', async () => {
    global.fetch = jest.fn(() => new Promise(() => {})) as unknown as typeof fetch;
    const started = Date.now();
    expect(await fetchServerOfficialPrices(50)).toBeNull();
    expect(Date.now() - started).toBeLessThan(1000);
  });
});
