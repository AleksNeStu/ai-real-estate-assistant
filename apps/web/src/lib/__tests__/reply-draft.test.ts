import en from '../../../messages/en.json';
import pl from '../../../messages/pl.json';
import ru from '../../../messages/ru.json';
import { letterTo, replyDraft, type DraftFacts } from '../reply-draft';

const catalogues = { en, pl, ru };

function draft(facts: DraftFacts, locale: keyof typeof catalogues = 'en'): string {
  const words: Record<string, string> = catalogues[locale].workspace.draft;
  // The library itself cannot be loaded here. These messages need two things of it.
  const t = (key: string, values: Record<string, string | number> = {}) =>
    words[key]
      .replace(/\{(\w+), plural,.* other \{([^}]*)\}\}/, (_, name, other) =>
        other.replace('#', String(values[name]))
      )
      .replace(/\{(\w+)\}/g, (_, name) => String(values[name]));
  return replyDraft(t, locale, facts);
}

const listing = {
  title: 'Bright flat',
  city: 'Kraków',
  price: 549_000,
  currency: 'PLN',
  listing_type: 'sale' as const,
  area_sqm: 54.5,
  rooms: 3,
};

it('says who it is for, what it is about, and who wrote it', () => {
  expect(draft({ client: 'Jan', agent: 'Anna', listing })).toBe(
    [
      'Hello Jan,',
      'thank you for your message about “Bright flat”.',
      'In short: PLN 549,000, 54.5 m², 3 rooms.',
      'When would it suit you to talk?',
      'Best regards\nAnna',
    ]
      .join('\n\n')
      .replace('PLN 549', 'PLN\u00a0549')
  );
});

it.each(['en', 'pl', 'ru'] as const)('states no number that is not on the page, in %s', (locale) => {
  const known = ['549000', '545', '3', '2'];
  const numbers = (text: string) =>
    (text.match(/\d[\d.,\u00a0\u202f]*/g) ?? []).map((found) => found.replace(/\D/g, ''));

  const written = numbers(draft({ client: 'Jan', agent: 'Anna', listing }, locale));

  expect(written.length).toBeGreaterThan(0);
  expect(written.filter((number) => !known.includes(number))).toEqual([]);
  expect(numbers(draft({ client: 'Jan' }, locale))).toEqual([]);
});

it('leaves out what nobody stated', () => {
  const text = draft({ client: 'Jan', listing: { city: 'Kraków', listing_type: 'sale' } });

  expect(text).toContain('about “Kraków”');
  expect(text).not.toMatch(/In short|undefined|null|NaN/);
  expect(text).toMatch(/Best regards$/);
});

it('tells a rent from a price', () => {
  expect(draft({ client: 'Jan', listing: { ...listing, listing_type: 'rent' } })).toContain(
    'a month'
  );
});

it('opens the letter with every line in its place', () => {
  expect(letterTo('jan+1@example.com', 'Your message', 'Hi & bye\nAnna')).toBe(
    'mailto:jan%2B1@example.com?subject=Your%20message&body=Hi%20%26%20bye%0D%0AAnna'
  );
});
