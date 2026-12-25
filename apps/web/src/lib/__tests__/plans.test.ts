import fs from 'fs';
import path from 'path';
import { describe, it, expect } from '@jest/globals';

import { formatPrice } from '@/lib/format';
import { PLAN_ORDER, PLANS } from '@/lib/plans';

/**
 * A price is written in one place: `lib/plans.ts`.
 *
 * The price used to live in every message catalogue and in two sentences of
 * each, and one missed edit was a page that quoted two prices. The catalogues
 * carry a slot, and this guard fails the moment an amount is written into one.
 * The README and the changelog have no slots, so their amounts are compared.
 */
const ROOT = path.join(__dirname, '..', '..', '..', '..', '..');
const MESSAGES = path.join(ROOT, 'apps', 'web', 'messages');

/** Every amount of euros or dollars a text states. */
const amounts = (text: string) =>
  [...text.matchAll(/(?:[€$]|EUR |USD )(\d+)(?![\d,.]*\s*(?:tys|k\b))|(\d+) ?(?:€|EUR|USD)/g)].map(
    (match) => Number(match[1] ?? match[2])
  );

describe('the plans', () => {
  it('are two: the free one and the hosted one', () => {
    expect(PLAN_ORDER).toEqual(['free', 'hosted']);
    expect(Object.keys(PLANS).sort()).toEqual(['free', 'hosted']);
  });

  it('cost nothing, and 22 euros a month or 18 when a year is paid', () => {
    expect(PLANS.free).toMatchObject({ currency: 'EUR', monthly: 0, yearly: 0 });
    expect(PLANS.hosted).toMatchObject({ currency: 'EUR', monthly: 22, yearly: 18 });
    expect(PLANS.hosted).toMatchObject({ people: 3, trialDays: 14 });
  });

  it('are written the way the reader of the page writes money', () => {
    const { monthly, currency } = PLANS.hosted;
    expect(formatPrice(monthly, currency, 'en')).toBe('€22');
    expect(formatPrice(monthly, currency, 'pl')).toMatch(/^22\s€$/);
  });

  for (const file of fs.readdirSync(MESSAGES).filter((name) => name.endsWith('.json'))) {
    it(`${file} writes no plan price of its own`, () => {
      const { landing, gate } = JSON.parse(fs.readFileSync(path.join(MESSAGES, file), 'utf-8'));
      expect(amounts(JSON.stringify({ landing, gate }))).toEqual([]);
    });
  }

  it('the README states the price of the plan and no other', () => {
    const readme = fs.readFileSync(path.join(ROOT, 'README.md'), 'utf-8');
    const stated = new Set(amounts(readme));
    expect([...stated].sort()).toEqual([PLANS.hosted.yearly, PLANS.hosted.monthly]);
  });

  it('the last release of the changelog that names a price states the same', () => {
    const changelog = fs.readFileSync(path.join(ROOT, 'CHANGELOG.md'), 'utf-8');
    const named = changelog
      .split('\n## [')
      .slice(1)
      .map(amounts)
      .find((prices) => prices.length);
    expect(named?.sort()).toEqual([PLANS.hosted.yearly, PLANS.hosted.monthly]);
  });
});
