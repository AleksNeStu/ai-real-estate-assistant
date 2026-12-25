import { webManifest } from '@/lib/web-manifest';
import { extensions } from '@/extensions';

describe('the web manifest', () => {
  const before = { ...extensions };
  afterEach(() => {
    Object.assign(extensions, { site: before.site, locales: before.locales, without: before.without });
  });

  it('is the one of the demo while nothing is set', () => {
    Object.assign(extensions, { site: undefined, locales: undefined, without: undefined });
    const manifest = webManifest();
    expect(manifest.name).toBe('PropVector AI Demo');
    expect(manifest.shortcuts).toHaveLength(2);
  });

  it('says the name and the words of a site of its own, and opens only its pages', () => {
    Object.assign(extensions, {
      site: {
        name: 'Other',
        publisher: { name: 'O', url: 'https://o.example' },
        title: () => '',
        description: (locale: string) => `about ${locale}`,
        keywords: [],
        llms: '',
      },
      locales: ['de'],
      without: ['/search', '/favorites'],
    });
    const manifest = webManifest();
    expect(manifest).toMatchObject({ name: 'Other', description: 'about de', lang: 'de' });
    expect(manifest.shortcuts).toEqual([]);
    expect(JSON.stringify(manifest)).not.toContain('Demo');
  });
});
