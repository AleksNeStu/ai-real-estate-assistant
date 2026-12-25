import { extensions } from '../extensions';
import { hasPage } from './distribution';
import base from './web-manifest.json';

/** What a browser reads to install the site. A site of its own says its own name and words. */
export function webManifest() {
  const { site, locales } = extensions;
  const shortcuts = base.shortcuts.filter(({ url }) => hasPage(url));
  if (!site) return { ...base, shortcuts };
  const lang = locales?.[0] ?? base.lang;
  return {
    ...base,
    name: site.name,
    short_name: site.name,
    description: site.description(lang),
    lang,
    screenshots: base.screenshots.map((picture) => ({
      ...picture,
      src: site.image ?? picture.src,
      label: site.name,
    })),
    shortcuts,
  };
}
