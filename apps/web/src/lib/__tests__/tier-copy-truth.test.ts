/**
 * What the public pages promise, held against what was decided.
 *
 * There are two plans. The free one is this repository, and every line of it is
 * in the tree. The hosted one is planned: it has six things on top, and nobody
 * can buy it yet, so wherever its price stands the word "planned" stands too.
 *
 * The page used to sell more than that: feeds of live listings in many
 * countries, a CRM with sync, enterprise controls. None of it is coming, and a
 * promise nobody keeps is found by the first customer. This file fails when one
 * of them returns to a surface a visitor reads.
 */

import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { describe, it, expect } from '@jest/globals';

import { frozenLocales, locales, maintainedLocales } from '@/i18n/config';
import { LLMS_TXT_BASE } from '../llms-txt';
import { PLANS } from '../plans';

const ROOT = join(process.cwd(), '..', '..');
const read = (path: string) => readFileSync(join(ROOT, path), 'utf-8').replace(/\r\n/g, '\n');
const README = read('README.md');

type Tree = { [key: string]: unknown };
const catalogue = (locale: string) => JSON.parse(read(`apps/web/messages/${locale}.json`)) as Tree;
const at = (tree: Tree, path: string) =>
  path.split('.').reduce<unknown>((node, key) => (node as Tree | undefined)?.[key], tree);

/** The parts of a catalogue that speak about the product and its plans. */
function publicCopy(locale: string): string {
  const { landing, gate, seo, footer, shell } = catalogue(locale);
  return JSON.stringify({ landing, gate, seo, footer, shell }, null, 1);
}

/** What is promised nowhere any more, in the words of every language it stood in. */
const DROPPED: [string, RegExp][] = [
  ['SSO', /\bSSO\b|single sign-on/i],
  ['an SLA', /\bSLAs?\b/],
  ['white label', /white-?\s?label|marque blanche/i],
  ['an enterprise plan', /enterprise|dużych firm|корпоративн|empresariales|peças de empresa/i],
  ['a support contract', /support contract|umowa o wsparcie|договор на поддержку/i],
  ['a certificate', /\bSOC ?2\b|ISO ?27001/i],
  [
    'live listings',
    /live (listing |data )?feeds|live data|live provider|managed, many countries|oferty na bieżąco|живы[ех] (ленты|объявления|данные)|Live-(Daten|Provider)|données en direct|flux d’annonces en direct(,| dans)|datos en vivo|dati live|dados ao vivo/i,
  ],
  ['more countries', /more countries|więcej krajów|больше стран|davantage de pays/i],
  [
    'a CRM with sync',
    /AI CRM|CRM IA|CRM sync|CRM connectors|[Bb]i-?directional|HubSpot|Pipedrive|synchronizacj\S+ z CRM|[Kk]onektory CRM|[Кк]оннекторы CRM/,
  ],
  ['codes from an app', /TOTP|authenticator app|two-factor|2FA/i],
  ['the old price', /\$ ?29|\bPro\b \(|Hosted Pro|Pro \/ /],
];

const SURFACES: [string, () => string][] = [
  ['README.md', () => README],
  ['llms.txt', () => LLMS_TXT_BASE],
  ['CONTRIBUTING.md', () => read('CONTRIBUTING.md')],
  ['docs/architecture/ARCHITECTURE.md', () => read('docs/architecture/ARCHITECTURE.md')],
  ['the page head', () => read('apps/web/src/app/[locale]/layout.tsx')],
  ...locales.map((locale): [string, () => string] => [
    `the ${locale} catalogue`,
    () => publicCopy(locale),
  ]),
];

describe('a dropped promise stays dropped', () => {
  describe.each(SURFACES)('%s', (_, text) => {
    it.each(DROPPED)('does not promise %s', (_name, pattern) => {
      expect(text().match(pattern)?.[0]).toBeUndefined();
    });
  });

  it('no surface calls a price an official appraisal', () => {
    // The words may stand only where the page says what it is not.
    for (const [name, text] of SURFACES) {
      for (const [sentence] of text().matchAll(
        /[^."\n]*(operat\w* szacunkow|appraisal)[^."\n]*/gi
      )) {
        expect(`${name}: ${sentence}`).toMatch(/(^|[^\p{L}])(not|no|nie|не)[^\p{L}]|\?/iu);
      }
    }
  });
});

/** The rows of the first table after a heading. */
function rows(heading: string): { capability: string; free: string; hosted: string }[] {
  const from = README.indexOf(heading);
  expect(from).toBeGreaterThan(-1);
  const table = README.slice(from)
    .slice(README.slice(from).indexOf('\n|') + 1)
    .split('\n\n')[0];
  return table
    .split('\n')
    .slice(2)
    .map((line) =>
      line
        .split('|')
        .slice(1, -1)
        .map((cell) => cell.trim())
    )
    .map(([capability, free, hosted]) => ({ capability, free, hosted }));
}

/** In the tree today, so in the free column. */
const FREE: RegExp[] = [
  /search/i,
  /chat/i,
  /own keys/i,
  /price register of all Poland/i,
  /price analysis.*PDF/i,
  /workspace.*listings with photos.*clients.*Today.*matching.*shortlists/i,
  /agency with roles/i,
  /alerts/i,
  /mortgage/i,
];

/** What only the hosted plan has or will have. The last is there today. */
const HOSTED: RegExp[] = [
  /descriptions made only of the facts/i,
  /check of a listing before it is published/i,
  /weekly report for the seller/i,
  /search and an enquiry form for the agency's own website/i,
  /MCP server/i,
  /many agencies on one installation/i,
];

describe('the comparison in the README', () => {
  const table = () => rows('## The hosted version');

  it.each(FREE)('gives %s away', (pattern) => {
    const row = table().find(({ capability }) => pattern.test(capability));
    expect(row).toMatchObject({ free: 'Free', hosted: 'Included' });
  });

  it('names the six things of the hosted plan, and says which are planned', () => {
    const added = table().filter(({ free }) => free === '—');
    expect(added).toHaveLength(HOSTED.length);
    for (const pattern of HOSTED) {
      expect(added.find(({ capability }) => pattern.test(capability))?.hosted).toBe(
        pattern === HOSTED.at(-1) ? 'Included' : 'Planned'
      );
    }
  });

  it('says the price, the people and the free days', () => {
    const { monthly, yearly, people, trialDays } = PLANS.hosted;
    const line = README.split('\n\n').find((paragraph) => paragraph.includes(`€${monthly}`));
    expect(line).toContain(`€${yearly}`);
    expect(line).toMatch(new RegExp(`up to\\s+\`?${people}\`? people`));
    expect(line).toMatch(new RegExp(`${trialDays}\`? days`));
  });
});

describe('the comparison on the landing', () => {
  type Row = { cap: string; repo: string; repoState: string; pv: string };
  const table = (locale: string) => at(catalogue(locale), 'landing.compare.rows') as Row[];

  it('promises the same six things and no seventh', () => {
    const added = table('en').filter(({ repoState }) => repoState === 'hosted');
    expect(added).toHaveLength(HOSTED.length);
    for (const pattern of HOSTED) {
      expect(added.find(({ cap }) => pattern.test(cap))?.pv).toBe(
        pattern === HOSTED.at(-1) ? 'Included' : 'Planned'
      );
    }
  });

  it.each([...maintainedLocales])('has the same rows in %s', (locale) => {
    expect(table(locale).map(({ repoState }) => repoState)).toEqual(
      table('en').map(({ repoState }) => repoState)
    );
  });

  it.each([...maintainedLocales])('does not say in %s that the hosted plan is still to come', (locale) => {
    const planned = /planned|w planach|planowan|в планах|планируется/i;
    const copy = catalogue(locale);
    for (const path of [
      'landing.plans',
      'landing.exits.hosted',
      'landing.studio.propvector.body',
      'landing.footer.tagline',
      'gate.hostedPrice',
      'landing.faq.a6',
    ]) {
      expect(JSON.stringify(at(copy, path))).not.toMatch(planned);
    }
  });
});

describe('a frozen catalogue', () => {
  // Nobody translates these any more. What they said about the plans and about
  // the first screen is out of date, so they say it in English.
  it.each([...frozenLocales])(
    '%s leaves the plans and the first screen to the English',
    (locale) => {
      const copy = catalogue(locale);
      for (const path of [
        'landing.hero.title',
        'landing.hero.body',
        'landing.plans',
        'landing.compare.body',
        'landing.compare.rows',
        'landing.exits.hosted.body',
        'landing.studio.propvector.body',
        'landing.data.body',
        'landing.finalCta',
        'landing.faq.a3',
        'landing.faq.a4',
        'landing.faq.a6',
        'gate.hostedPrice',
      ]) {
        expect(`${path}: ${JSON.stringify(at(copy, path))}`).toBe(`${path}: undefined`);
      }
    }
  );
});
