import { SITE_NAME } from '@/lib/distribution';
import { robotsTxt as policy } from '@/lib/robots-txt';
import { SITE_URL } from '@/lib/site';

/**
 * The robots.txt is the policy the deployment publishes to every crawler.
 *
 * It had no test, and it carries two couplings that nothing guarded: the
 * sitemap line names the public address, and the private areas are listed
 * one by one. A deployment on another address would have pointed the
 * crawlers at a sitemap that does not exist there.
 */

const robotsTxt = policy();

describe('the robots.txt of the deployment', () => {
  it('points at the sitemap of this deployment', () => {
    expect(robotsTxt).toContain(`Sitemap: ${SITE_URL.origin}/sitemap.xml`);
    expect(robotsTxt.startsWith(`# ${SITE_NAME} - ${SITE_URL.origin}\n`)).toBe(true);
  });

  it('lets the crawlers in', () => {
    expect(robotsTxt).toContain('User-agent: *');
    expect(robotsTxt).toMatch(/User-agent: \*\s*\nAllow: \//);
  });

  /** The groups of the file: the bots that head a group and the rules under them. */
  const groups = robotsTxt
    .replace(/#.*$/gm, '')
    .split(/\n(?=User-agent:)/)
    .reduce<{ bots: string[]; rules: string[] }[]>((all, chunk) => {
      const lines = chunk.split('\n').map((line) => line.trim()).filter(Boolean);
      const bots = lines.filter((line) => /^User-agent:/i.test(line)).map((l) => l.split(': ')[1]);
      const rules = lines.filter((line) => /^(Allow|Disallow):/i.test(line));
      const last = all[all.length - 1];
      // Consecutive User-agent lines share the rules that follow them.
      if (last && last.rules.length === 0) {
        last.bots.push(...bots);
        last.rules.push(...rules);
      } else if (bots.length) all.push({ bots, rules });
      return all;
    }, []);

  it('keeps the private areas out for every bot it names, not only for the last one', () => {
    // A crawler obeys the one group that names it. The rules used to stand
    // after the last group, so they applied to one bot of eleven.
    expect(groups.length).toBeGreaterThan(1);
    for (const group of groups) {
      for (const path of ['/api/', '/*/auth/', '/*/settings', '/*/favorites', '/*/admin']) {
        expect([group.bots, group.rules]).toEqual([
          group.bots,
          expect.arrayContaining([`Disallow: ${path}`]),
        ]);
      }
    }
  });

  it('names the answer engines and the AI crawlers it wants to be cited by', () => {
    const named = groups.flatMap((group) => group.bots);
    expect(named).toEqual(
      expect.arrayContaining([
        'OAI-SearchBot',
        'ChatGPT-User',
        'Claude-SearchBot',
        'Claude-User',
        'PerplexityBot',
        'Perplexity-User',
        'GPTBot',
        'ClaudeBot',
        'Google-Extended',
      ])
    );
  });
});
