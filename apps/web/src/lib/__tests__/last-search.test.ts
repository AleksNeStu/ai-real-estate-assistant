import { lastSearchHref, rememberSearch } from '../last-search';

describe('the search a visitor is in the middle of', () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    window.history.replaceState(null, '', '/en/search?city=Krak%C3%B3w');
  });
  afterEach(() => jest.restoreAllMocks());

  it('puts the question in the address and gives it back to the listing page', () => {
    rememberSearch({ q: 'two rooms', city: undefined });
    expect(window.location.search).toBe('?q=two+rooms');
    expect(lastSearchHref('en')).toBe('/en/search?q=two+rooms');
  });

  it('is the empty search page before a search, and in another language', () => {
    expect(lastSearchHref('en')).toBe('/en/search');
    rememberSearch({ q: 'x' });
    expect(lastSearchHref('pl')).toBe('/pl/search');
  });

  it('never returns an address of another site', () => {
    window.sessionStorage.setItem('aire:last-search', 'https://example.com/en/search');
    expect(lastSearchHref('en')).toBe('/en/search');
  });

  it('still writes the address when the browser keeps no storage', () => {
    jest.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('denied');
    });
    jest.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('denied');
    });
    rememberSearch({ q: 'flat' });
    expect(window.location.search).toContain('q=flat');
    expect(lastSearchHref('en')).toBe('/en/search');
  });
});
