import { SITE_NAME } from './distribution';
import { absoluteUrl } from './site';

/** Areas no crawler has a use for. The account pages answer everybody with a gate. */
const PRIVATE = [
  '/api/',
  '/*/admin',
  '/*/auth/',
  '/*/settings',
  '/*/usage',
  '/*/leads',
  '/*/agent-analytics',
  '/*/documents',
  '/*/favorites',
  '/*/saved-searches',
];

const GROUPS: [string, string[]][] = [
  [
    'Everyone else',
    ['*'],
  ],
  [
    'AI search and answer engines: they read a page to answer a question and link to it',
    ['OAI-SearchBot', 'ChatGPT-User', 'Claude-SearchBot', 'Claude-User', 'PerplexityBot', 'Perplexity-User', 'Applebot', 'DuckAssistBot', 'MistralAI-User'],
  ],
  [
    'Search engines',
    ['Googlebot', 'Bingbot'],
  ],
  [
    'Model training: allowed on purpose, the project wants to be known',
    ['GPTBot', 'ClaudeBot', 'Google-Extended', 'Applebot-Extended', 'CCBot', 'Bytespider', 'meta-externalagent'],
  ],
];

/**
 * The policy this site publishes to every crawler. It names the site and its own sitemap: as a
 * file it sent the crawlers of every other site to the sitemap of the demo.
 *
 * A crawler obeys only the group that names it, so the private areas are repeated in every group.
 */
export function robotsTxt(): string {
  const rules = ['Allow: /', ...PRIVATE.map((path) => `Disallow: ${path}`)];
  const groups = GROUPS.map(([why, bots]) =>
    [`# ${why}`, ...bots.map((bot) => `User-agent: ${bot}`), ...rules].join('\n')
  );
  return [
    `# ${SITE_NAME} - ${absoluteUrl('/').replace(/\/$/, '')}`,
    ...groups,
    `Sitemap: ${absoluteUrl('/sitemap.xml')}`,
    `# A summary for language models: ${absoluteUrl('/llms.txt')}`,
  ].join('\n\n').concat('\n');
}
