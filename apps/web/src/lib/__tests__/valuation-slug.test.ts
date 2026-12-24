import {
  decodeValuationSlug,
  encodeValuationSlug,
  foldToAscii,
  normalizeAddressPart,
  spelledAddress,
  subjectOfForm,
} from '../valuation-slug';

describe('the slug of a valuation', () => {
  it('names the place', () => {
    const slug = encodeValuationSlug({
      city: 'Kraków',
      street: 'Myśliwska',
      area_sqm: 60,
      rooms: 3,
    });

    expect(slug).toBe('krakow~mysliwska~60~3');
  });

  it('is the same for the same place', () => {
    const first = encodeValuationSlug({
      city: 'Kraków',
      street: 'Myśliwska',
      area_sqm: 60,
      rooms: 3,
    });
    const second = encodeValuationSlug({
      city: '  kraków ',
      street: 'MYŚLIWSKA',
      area_sqm: 60,
      rooms: 3,
    });

    expect(first).toBe(second);
  });

  it('folds the letters that do not decompose', () => {
    // Without a transliteration table "Łódź" loses the L and the Z and
    // becomes "odz" - a link to a street that does not exist.
    expect(foldToAscii('Łódź')).toBe('lodz');
    expect(foldToAscii('Kraków')).toBe('krakow');
  });

  it('carries a number the reader did not give as absent', () => {
    const slug = encodeValuationSlug({ city: 'Kraków', street: 'Myśliwska' });

    expect(slug).toBe('krakow~mysliwska~x~x');
  });

  it('has no link for a place it cannot name', () => {
    expect(encodeValuationSlug({ city: '' })).toBe('');
  });

  it('normalises a name into a URL part', () => {
    expect(normalizeAddressPart('  al. 3 Maja  ')).toBe('al_d-3-maja');
    expect(normalizeAddressPart('---')).toBe('');
  });
});

describe('decoding a slug', () => {
  it('gives the place back', () => {
    const subject = decodeValuationSlug('krakow~mysliwska~60~3');

    expect(subject).toEqual({
      city: 'krakow',
      street: 'mysliwska',
      area_sqm: 60,
      rooms: 3,
    });
  });

  it('leaves out a number the reader did not give', () => {
    const subject = decodeValuationSlug('krakow~mysliwska~x~x');

    expect(subject?.area_sqm).toBeUndefined();
    expect(subject?.rooms).toBeUndefined();
  });

  it('refuses a slug that names no place', () => {
    expect(decodeValuationSlug('')).toBeNull();
    expect(decodeValuationSlug('krakow')).toBeNull();
    expect(decodeValuationSlug('krakow~mysliwska~60')).toBeNull();
    expect(decodeValuationSlug('~mysliwska~60~3')).toBeNull();
  });

  it('refuses a part that claims to be a number and is not', () => {
    expect(decodeValuationSlug('krakow~mysliwska~sixty~3')).toBeNull();
    expect(decodeValuationSlug('krakow~mysliwska~60~zero')).toBeNull();
  });

  it('round-trips a place', () => {
    const subject = { city: 'Łódź', street: 'Piotrkowska', area_sqm: 45, rooms: 2 };

    expect(decodeValuationSlug(encodeValuationSlug(subject))).toEqual({
      city: 'łodz',
      street: 'piotrkowska',
      area_sqm: 45,
      rooms: 2,
    });
  });

  // The register folds "ó" and "ś" before it compares, and nothing else: an "ł",
  // a space, a hyphen and a dot have to come out of the link as they went in.
  // Długa in Kraków used to be answered with the whole city, Łódź with nothing.
  it.each([
    ['Kraków', 'Długa', 'krakow', 'długa'],
    ['Warszawa', 'Aleje Jerozolimskie', 'warszawa', 'aleje jerozolimskie'],
    ['Bielsko-Biała', '3 Maja', 'bielsko-biała', '3 maja'],
    ['Kraków', 'ks. Wincentego Turka', 'krakow', 'ks. wincentego turka'],
  ])('keeps what the register compares: %s, %s', (city, street, folded, street_) => {
    const slug = encodeValuationSlug({ city, street });

    expect(slug).toMatch(/^[a-z0-9_~-]+$/);
    expect(decodeValuationSlug(slug)).toEqual({ city: folded, street: street_ });
  });

  it('still opens a link that was made before', () => {
    expect(decodeValuationSlug('warszawa~aleje-jerozolimskie~60~x')?.street).toBe(
      'aleje jerozolimskie'
    );
  });
});

describe('the address a visitor typed', () => {
  it('is a city, a street and an area', () => {
    expect(subjectOfForm({ city: ' Kraków ', street: 'Długa', area: '55' })).toEqual({
      city: 'Kraków',
      street: 'Długa',
      area_sqm: 55,
    });
  });

  it.each([
    ['ul. Długa 5/12', 'Długa'],
    ['ulica Długa 5a', 'Długa'],
    ['Długa 5 m. 3', 'Długa'],
    ['3 Maja', '3 Maja'],
    ['os. Centrum C 14', 'os. Centrum C'],
  ])('reads the street out of "%s"', (typed, street) => {
    expect(subjectOfForm({ city: 'Kraków', street: typed })?.street).toBe(street);
  });

  it('takes an area with a comma, and leaves out one that is no number', () => {
    expect(subjectOfForm({ city: 'Kraków', street: 'Długa', area: '55,5' })?.area_sqm).toBe(55.5);
    expect(
      subjectOfForm({ city: 'Kraków', street: 'Długa', area: 'big' })?.area_sqm
    ).toBeUndefined();
  });

  it('names no place without a city or a street', () => {
    expect(subjectOfForm({ street: 'Długa' })).toBeNull();
    expect(subjectOfForm({ city: 'Kraków', street: ' ' })).toBeNull();
    expect(subjectOfForm({ city: ['Kraków', 'Łódź'], street: 'Długa' })?.city).toBe('Kraków');
  });
});

describe('the address as it is written', () => {
  const sales = [{ address: 'DŁUGA, 60, KRAKÓW' }];

  it('takes the spelling of the register', () => {
    expect(spelledAddress({ city: 'krakow', street: 'długa' }, sales)).toBe('Długa, Kraków');
  });

  it('keeps the capital letters of a name the register does not have', () => {
    expect(spelledAddress({ city: 'krakow', street: 'nowa-wola 3 maja' }, sales)).toBe(
      'Nowa-Wola 3 Maja, Kraków'
    );
    expect(spelledAddress({ city: 'krakow' }, [])).toBe('Krakow');
  });
});
