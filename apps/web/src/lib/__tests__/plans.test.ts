import fs from 'fs';
import path from 'path';
import { describe, it, expect } from '@jest/globals';

import { formatPlanAmount, PLAN_ORDER, PLANS } from '@/lib/plans';

/**
 * A price is written in one place: `lib/plans.ts`.
 *
 * The Pro price used to live in nine message catalogues and in two sentences
 * of each - a change of price was eighteen edits, and one missed edit was a
 * page that quoted two prices. The catalogues now carry a `{price}` slot, and
 * this guard fails the moment an amount is written into one again.
 */
const MESSAGES = path.join(__dirname, '..', '..', '..', 'messages');

describe('the plans', () => {
  it('lists free, pro and enterprise in that order', () => {
    expect(PLAN_ORDER).toEqual(['free', 'pro', 'enterprise']);
  });

  it('formats the listed amounts and leaves the custom one unlisted', () => {
    expect(formatPlanAmount(PLANS.free)).toBe('$0');
    expect(formatPlanAmount(PLANS.pro)).toBe(`$${PLANS.pro.amount}`);
    expect(formatPlanAmount(PLANS.enterprise)).toBeNull();
  });

  for (const file of fs.readdirSync(MESSAGES).filter((name) => name.endsWith('.json'))) {
    it(`${file} writes no plan price of its own`, () => {
      const text = fs.readFileSync(path.join(MESSAGES, file), 'utf-8');
      expect(text).not.toContain(`$${PLANS.pro.amount}`);
    });
  }
});
