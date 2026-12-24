import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { describe, it, expect } from '@jest/globals';

import { metrics } from '@/lib/metrics';
import { locales } from '@/i18n/config';
import { LLMS_TXT_BASE } from '../llms-txt';

/**
 * The accuracy the project publishes is the one that was measured.
 *
 * `python -m services.deed_backtest` writes the measurement, and it changes
 * whenever the register is loaded anew. The web app reads a snapshot of it; the
 * README, llms.txt and the guide have no slots, so their figures are compared
 * with the measurement here.
 */
const ROOT = join(process.cwd(), '..', '..');
const read = (path: string) => readFileSync(join(ROOT, path), 'utf-8').replace(/\r\n/g, '\n');

type Figures = { tested: number; median_error: number; within_20: number };
const measured = JSON.parse(read('apps/api/data/rcn/accuracy.json')) as Figures & {
  measured_on: string;
  counties: Record<string, Figures>;
};
const register = JSON.parse(read('apps/api/data/rcn/counties.json')) as {
  names: Record<string, string>;
  without_town: string[];
};

const percent = (share: number) => `${(share * 100).toFixed(1)}%`;
const count = new Intl.NumberFormat('en-US').format;

describe('the published accuracy', () => {
  it('is a snapshot of the measurement', () => {
    expect(metrics.accuracy).toEqual({
      measured_on: measured.measured_on,
      tested: measured.tested,
      counties: Object.keys(measured.counties).length,
      median_error: measured.median_error,
      within_20: measured.within_20,
      warsaw_error: measured.counties['1465'].median_error,
      krakow_error: measured.counties['1261'].median_error,
      largest_error: Math.max(...Object.values(measured.counties).map((c) => c.median_error)),
      register_counties: Object.keys(register.names).length,
      counties_without_town: register.without_town.length,
    });
  });

  it.each([
    ['README.md', () => read('README.md')],
    ['llms.txt', () => LLMS_TXT_BASE],
    ['the guide', () => read('docs/guides/price-register.md')],
  ])('%s states the measured figures', (_, text) => {
    const said = text().replace(/[`*]/g, '').replace(/\s+/g, ' ');
    expect(said).toContain(`${count(measured.tested)} sales`);
    expect(said).toContain(`${Object.keys(measured.counties).length} counties`);
    expect(said).toContain(percent(measured.median_error));
  });

  it.each([...locales])('the %s catalogue writes none of them down', (locale) => {
    const { landing } = JSON.parse(read(`apps/web/messages/${locale}.json`));
    const copy = JSON.stringify(landing).replace(/[\s,.  ]/g, '');
    expect(copy).not.toContain(String(measured.tested));
    expect(copy).not.toContain('158%');
  });
});
