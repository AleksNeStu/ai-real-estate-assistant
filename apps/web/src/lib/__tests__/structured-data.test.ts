import fs from 'fs';
import path from 'path';
import { buildFaqStructuredData, buildStructuredData, inlineJsonLd } from '../structured-data';
import { SITE_URL } from '../site';
import { locales } from '@/i18n/config';

describe('buildStructuredData', () => {
  const locale = 'en' as const;
  const result = buildStructuredData(locale);

  it('returns an object with @context set to schema.org', () => {
    expect(result['@context']).toBe('https://schema.org');
  });

  it('returns an @graph array', () => {
    expect(Array.isArray(result['@graph'])).toBe(true);
  });

  it('@graph contains exactly one Organization', () => {
    const graph = result['@graph'] as unknown[];
    const organizations = graph.filter(
      (item) => typeof item === 'object' && item !== null && (item as Record<string, unknown>)['@type'] === 'Organization'
    );
    expect(organizations).toHaveLength(1);
  });

  it('@graph contains exactly one WebSite', () => {
    const graph = result['@graph'] as unknown[];
    const websites = graph.filter(
      (item) => typeof item === 'object' && item !== null && (item as Record<string, unknown>)['@type'] === 'WebSite'
    );
    expect(websites).toHaveLength(1);
  });

  it('@graph contains exactly one SoftwareApplication', () => {
    const graph = result['@graph'] as unknown[];
    const apps = graph.filter(
      (item) => typeof item === 'object' && item !== null && (item as Record<string, unknown>)['@type'] === 'SoftwareApplication'
    );
    expect(apps).toHaveLength(1);
  });

  it('SoftwareApplication has offers.price of 0 (MIT free)', () => {
    const graph = result['@graph'] as Record<string, unknown>[];
    const app = graph.find((item) => item['@type'] === 'SoftwareApplication');
    expect(app).toBeDefined();
    const offer = app!.offers as Record<string, unknown>;
    expect(offer).toBeDefined();
    expect(offer.price).toBe('0');
  });

  it('SoftwareApplication has codeRepository pointing to the GitHub repo', () => {
    const graph = result['@graph'] as Record<string, unknown>[];
    const app = graph.find((item) => item['@type'] === 'SoftwareApplication');
    expect(app).toBeDefined();
    expect((app as Record<string, unknown>)['codeRepository']).toBe('https://github.com/AleksNeStu/ai-real-estate-assistant');
  });

  it('SoftwareApplication lists every language of the interface', () => {
    const graph = result['@graph'] as Record<string, unknown>[];
    const app = graph.find((item) => item['@type'] === 'SoftwareApplication');
    expect(app).toBeDefined();
    const langs = app!.availableLanguage as unknown[];
    expect(langs).toHaveLength(locales.length);
  });

  it('Organization has name NestLab Tech', () => {
    const graph = result['@graph'] as Record<string, unknown>[];
    const org = graph.find((item) => item['@type'] === 'Organization');
    expect(org).toBeDefined();
    expect(org!.name).toBe('NestLab Tech');
  });

  it('WebSite has name PropVector AI Demo', () => {
    const graph = result['@graph'] as Record<string, unknown>[];
    const site = graph.find((item) => item['@type'] === 'WebSite');
    expect(site).toBeDefined();
    expect(site!.name).toBe('PropVector AI Demo');
  });

  it('uses the SITE_URL origin for @id anchors', () => {
    const graph = result['@graph'] as Record<string, unknown>[];
    const origin = SITE_URL.origin;
    for (const item of graph) {
      const id = item['@id'] as string;
      expect(id).toBeDefined();
      expect(id.startsWith(origin)).toBe(true);
    }
  });

  it('does not contain dynamic star or test counts', () => {
    const json = JSON.stringify(result);
    // No runtime-derived dynamic claims. The star guard must match a star
    // *count* ("1,234 stars"), not the bare substring — a bare /star/i also
    // matches the word "quickstart" in the self-host FAQ answer, which is
    // static copy and legitimately allowed here.
    expect(json).not.toMatch(/[0-9][0-9,.]*\s*stars?\b/i);
    expect(json).not.toMatch(/test count/i);
    expect(json).not.toMatch(/[0-9]+["']\s*(stars?|tests?)/i);
  });

  it('links PropVector AI as a sameAs related URL, not as the canonical app', () => {
    const graph = result['@graph'] as Record<string, unknown>[];
    const org = graph.find((item) => item['@type'] === 'Organization') as Record<string, unknown>;
    const sameAs = org!.sameAs as string[];
    expect(sameAs).toContain('https://propvectorai.com');
    // PropVector AI is NOT the canonical URL of the application
    const canonicalUrls = graph.map((item) => item['@id'] as string);
    expect(canonicalUrls).not.toContain('https://propvectorai.com');
  });

  it('WebSite.inLanguage reflects the locale parameter', () => {
    const locale = 'pl' as const;
    const result = buildStructuredData(locale);
    const graph = result['@graph'] as Record<string, unknown>[];
    const site = graph.find((item) => item['@type'] === 'WebSite') as Record<string, unknown>;
    expect(site).toBeDefined();
    expect(site.inLanguage).toBe('pl');
  });

  it('carries no FAQ: the questions are on one page, and this graph is on all of them', () => {
    const graph = result['@graph'] as Record<string, unknown>[];
    expect(graph.some((item) => item['@type'] === 'FAQPage')).toBe(false);
  });

  it('builds the FAQ of a page from the strings that page shows', () => {
    const faq = buildFaqStructuredData([{ question: 'Pytanie?', answer: 'Odpowiedź.' }], {
      url: 'https://demo.propvectorai.com/pl',
      locale: 'pl',
    });
    expect(faq).toMatchObject({
      '@type': 'FAQPage',
      '@id': 'https://demo.propvectorai.com/pl#faq',
      inLanguage: 'pl',
      mainEntity: [{ name: 'Pytanie?', acceptedAnswer: { text: 'Odpowiedź.' } }],
    });
  });

  it('uses the translated description, keywords, and language names', () => {
    const result = buildStructuredData('pl' as const, {
      description: 'Opis testowy',
      keywords: 'kluczowe,wartości',
      languages: ['Jeden', 'Dwa', 'Trzy', 'Cztery', 'Pięć', 'Sześć', 'Siedem', 'Osiem', 'Dziewięć'],
    });
    const graph = result['@graph'] as Record<string, unknown>[];

    const app = graph.find((item) => item['@type'] === 'SoftwareApplication') as Record<string, unknown>;
    expect(app.description).toBe('Opis testowy');
    expect(app.availableLanguage).toHaveLength(9);
    expect((app.availableLanguage as string[])[0]).toBe('Jeden');

    const site = graph.find((item) => item['@type'] === 'WebSite') as Record<string, unknown>;
    expect(site.keywords).toBe('kluczowe,wartości');
  });

  it('falls back to the English defaults when no copy is given', () => {
    const result = buildStructuredData('de' as const);
    const graph = result['@graph'] as Record<string, unknown>[];
    const app = graph.find((item) => item['@type'] === 'SoftwareApplication') as Record<string, unknown>;
    expect(app.description).toContain('Open-source');
    expect(app.availableLanguage).toHaveLength(locales.length);
  });
});

describe('structured data as an inline script', () => {
  it('cannot be closed by a word of a listing or of the address', () => {
    const data = { name: '</script><script>alert(1)</script>', note: '<!-- x' };
    const text = inlineJsonLd(data);
    expect(text).not.toContain('<');
    expect(JSON.parse(text)).toEqual(data);
  });

  it('is the only way a page writes it', () => {
    const root = path.join(__dirname, '../..');
    const raw = (fs.readdirSync(root, { recursive: true }) as string[])
      .filter((file) => file.endsWith('.tsx'))
      .filter((file) => /__html:\s*JSON\.stringify/.test(fs.readFileSync(path.join(root, file), 'utf8')));
    expect(raw).toEqual([]);
  });
});
