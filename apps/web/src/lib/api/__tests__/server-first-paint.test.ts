/** @jest-environment node */
import {
  fetchServerAgents,
  fetchServerCatalogueStats,
  fetchServerMarket,
  fetchServerOfficialPrices,
  fetchServerPlaceCatalogue,
  fetchServerPlaceFigures,
  fetchServerRelated,
  readServerProperty,
} from '../server';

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

  it('does not keep a page waiting, and reads the register once for every page that asks', async () => {
    let answer: (value: Response) => void = () => {};
    let open = 0;
    let most = 0;
    global.fetch = jest.fn(async (url: string) => {
      if (url.endsWith('/places')) {
        return new Promise<Response>((resolve) => {
          answer = resolve;
        });
      }
      open += 1;
      most = Math.max(most, open);
      await Promise.resolve();
      open -= 1;
      return json({ slug: url.split('/').pop(), median_price_per_sqm: 10, sample_size: 100 });
    }) as unknown as typeof fetch;

    // The register is still measuring: both pages are served without a table.
    expect(await Promise.all([fetchServerOfficialPrices(20), fetchServerOfficialPrices(20)])).toEqual(
      [null, null]
    );
    expect(global.fetch).toHaveBeenCalledTimes(1);

    // The same reading goes on and answers the next page, one city at a time.
    const next = fetchServerOfficialPrices();
    answer(json({ places: [{ slug: 'a' }, { slug: 'b' }, { slug: 'c' }] }));
    expect((await next)?.length).toBe(3);
    expect(most).toBe(1);
  });

  it('waits for the list of places as long as it is told, and to the end when it is not', async () => {
    const list = { places: [{ slug: 'krakow' }] };
    global.fetch = jest.fn(
      () => new Promise<Response>((resolve) => setTimeout(() => resolve(json(list)), 60))
    ) as unknown as typeof fetch;

    expect(await fetchServerPlaceCatalogue(10)).toBeNull();
    expect(await fetchServerPlaceCatalogue(1000)).toEqual(list);
    expect(await fetchServerPlaceCatalogue()).toEqual(list);
  });

  it('hands over the listing it found, and nothing for an empty id or a broken body', async () => {
    global.fetch = jest.fn(async () => json({ id: 'p1' })) as unknown as typeof fetch;
    expect(await readServerProperty('p1')).toEqual({ status: 'found', property: { id: 'p1' } });
    expect(await readServerProperty('')).toEqual({ status: 'missing' });

    global.fetch = jest.fn(async () => json(null)) as unknown as typeof fetch;
    expect(await readServerProperty('p1')).toEqual({ status: 'unreachable' });
  });

  it('a first paint without data is null, so the browser asks again', async () => {
    global.fetch = jest.fn(async () => json({}, 500)) as unknown as typeof fetch;
    expect(await fetchServerCatalogueStats()).toBeNull();
    global.fetch = jest.fn(async () => json(null)) as unknown as typeof fetch;
    expect(await fetchServerCatalogueStats()).toBeNull();
    global.fetch = jest.fn(async () => {
      throw new Error('down');
    }) as unknown as typeof fetch;
    expect(await fetchServerMarket()).toEqual({ trends: null, indicators: null });
  });

  it('the market keeps the half that answered', async () => {
    global.fetch = jest.fn(async (url: string) =>
      url.includes('/market/trends') ? json({ data_points: [] }) : json({}, 503)
    ) as unknown as typeof fetch;
    expect(await fetchServerMarket()).toEqual({ trends: { data_points: [] }, indicators: null });
  });

  describe('the API key', () => {
    const env = process.env;
    afterEach(() => {
      process.env = env;
    });

    it.each([
      ['the primary key', { API_ACCESS_KEY: ' one ', API_ACCESS_KEYS: 'two' }, 'one'],
      ['the first rotated key', { API_ACCESS_KEY: '', API_ACCESS_KEYS: ' , two,three' }, 'two'],
      ['no key', { API_ACCESS_KEY: '', API_ACCESS_KEYS: '' }, undefined],
    ])('a server read carries %s', async (_name, keys, expected) => {
      process.env = { ...env, ...keys };
      const fetchMock = jest.fn(async (_url: string, _init: RequestInit) => json({ items: [] }));
      global.fetch = fetchMock as unknown as typeof fetch;
      await fetchServerAgents('rating & name', 12);
      const [url, init] = fetchMock.mock.calls[0];
      expect(url).toContain('page_size=12&sort_by=rating%20%26%20name');
      expect((init.headers as Record<string, string>)['X-API-Key']).toBe(expected);
    });

    it('the list of places and a place carry it too', async () => {
      process.env = { ...env, API_ACCESS_KEY: 'one' };
      const fetchMock = jest.fn(async (_url: string, _init: RequestInit) => json({ places: [] }));
      global.fetch = fetchMock as unknown as typeof fetch;
      await fetchServerPlaceCatalogue();
      await fetchServerPlaceFigures('krakow');
      const keys = fetchMock.mock.calls.map(
        ([, init]) => (init.headers as Record<string, string>)['X-API-Key']
      );
      expect(keys).toEqual(['one', 'one']);
    });
  });

  it('comparables are a list, whatever the backend says', async () => {
    global.fetch = jest.fn(async () => json({ properties: [{ id: 'a' }] })) as unknown as typeof fetch;
    expect(await fetchServerRelated('p1')).toEqual([{ id: 'a' }]);
    global.fetch = jest.fn(async () => json({})) as unknown as typeof fetch;
    expect(await fetchServerRelated('p1')).toEqual([]);
    global.fetch = jest.fn(async () => json({}, 500)) as unknown as typeof fetch;
    expect(await fetchServerRelated('p1')).toEqual([]);
    global.fetch = jest.fn(async () => {
      throw new Error('down');
    }) as unknown as typeof fetch;
    expect(await fetchServerRelated('p1')).toEqual([]);
  });

  it('a place the register does not cover is null, a register that is down is an error', async () => {
    global.fetch = jest.fn(async () => json({}, 404)) as unknown as typeof fetch;
    expect(await fetchServerPlaceFigures('nowhere')).toBeNull();
    global.fetch = jest.fn(async () => json({}, 503)) as unknown as typeof fetch;
    await expect(fetchServerPlaceFigures('krakow')).rejects.toThrow('503');
  });

  it('one city that did not answer does not empty the price table', async () => {
    global.fetch = jest.fn(async (url: string) => {
      if (url.endsWith('/places')) return json({ places: [{ slug: 'up' }, { slug: 'down' }] });
      if (url.endsWith('/down')) return json({}, 503);
      return json({ slug: 'up', median_price_per_sqm: 10, sample_size: 100 });
    }) as unknown as typeof fetch;
    expect((await fetchServerOfficialPrices())?.map((place) => place.slug)).toEqual(['up']);
  });
});
