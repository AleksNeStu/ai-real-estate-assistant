import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

import { locales } from '../../i18n/config';
import { buildStructuredData } from '../structured-data';
import { LLMS_TXT_BASE } from '../llms-txt';

/**
 * The three public surfaces — the FAQ JSON-LD, the message catalogues it is
 * built from, and llms.txt — have to agree with what the deployment actually
 * does.
 *
 * They used to say the demo answers with simulated responses over mock data.
 * It does not: the deployed instance answers with a real model (MiniMax), and
 * the valuation comes from the official register of notarial transaction
 * prices. What is still not live is a listing feed, and the seeded catalogue
 * is still only a browse surface.
 *
 * These tests are the drift guard. They read the backend's provider registry
 * too, because "19 providers" is exactly the kind of number that rots: the
 * registry grew a provider and the public copy did not.
 */

const MESSAGES_DIR = join(process.cwd(), 'messages');

/** The repository root, from apps/web. */
const REPO_ROOT = join(process.cwd(), '..', '..');

/** The backend's provider registry — the list the public copy has to match. */
const PROVIDER_REGISTRY = join(process.cwd(), '..', 'api', 'models', 'provider_factory.py');

/** How a provider key is written in the public copy. */
const PROVIDER_NAMES: Record<string, string> = {
  openai: 'OpenAI',
  anthropic: 'Anthropic',
  google: 'Google',
  grok: 'Grok',
  deepseek: 'DeepSeek',
  openrouter: 'OpenRouter',
  groq: 'Groq',
  mistral: 'Mistral',
  qwen: 'Qwen',
  zai: 'ZAI',
  moonshot: 'Moonshot',
  opencode: 'OpenCode',
  together: 'Together AI',
  fireworks: 'Fireworks AI',
  huggingface: 'HuggingFace',
  local: 'local runtime (OpenAI-compatible)',
  ollama: 'local Ollama',
  minimax: 'MiniMax',
  nvidia: 'NVIDIA NIM',
};

/** The wording a locale uses for the providers it does not translate. */
const PROVIDER_NAMES_BY_LOCALE: Record<string, Record<string, string>> = {
  en: {},
  pl: {
    local: 'lokalny serwer (OpenAI-kompatybilny)',
    ollama: 'lokalny Ollama',
  },
  ru: {
    local: 'локальный сервер (OpenAI-совместимый)',
    ollama: 'локальный Ollama',
  },
};

function message(locale: string): Record<string, unknown> {
  const raw = JSON.parse(readFileSync(join(MESSAGES_DIR, `${locale}.json`), 'utf-8')) as Record<
    string,
    unknown
  >;
  return raw;
}

function faqAnswer(locale: string): string {
  const catalogue = message(locale);
  const seo = catalogue.seo as Record<string, unknown>;
  const structuredData = seo.structuredData as Record<string, unknown>;
  const faq = structuredData.faq as Record<string, string>;
  return faq.a4;
}

function faqProviderAnswer(locale: string): string {
  const catalogue = message(locale);
  const seo = catalogue.seo as Record<string, unknown>;
  const structuredData = seo.structuredData as Record<string, unknown>;
  const faq = structuredData.faq as Record<string, string>;
  return faq.a7;
}

/** The answer that states how many deployment targets the project supports. */
function faqDeploymentAnswer(locale: string): string {
  const catalogue = message(locale);
  const seo = catalogue.seo as Record<string, unknown>;
  const structuredData = seo.structuredData as Record<string, unknown>;
  const faq = structuredData.faq as Record<string, string>;
  return faq.a9;
}

/** The provider keys the backend registry declares. */
function registryProviders(): string[] {
  const source = readFileSync(PROVIDER_REGISTRY, 'utf-8');
  const keys = [...source.matchAll(/"([a-z0-9_]+)":\s*"models\.providers\.[a-z0-9_]+"/g)].map(
    (match) => match[1]
  );
  return [...new Set(keys)];
}

/** The provider names the llms.txt FAQ answer lists, without the "and". */
function llmsProviderAnswer(): { count: number; names: string[] } {
  const line = LLMS_TXT_BASE.match(/A: (\d+) — (OpenAI.+?)\. Automatic fallback chain\./);
  if (!line) throw new Error('The llms.txt FAQ no longer names its LLM providers.');
  return {
    count: Number(line[1]),
    names: line[2]
      .split(', ')
      .map((name) => name.replace(/^and /, ''))
      .filter(Boolean),
  };
}

describe('the public surfaces do not contradict the deployment', () => {
  describe('the FAQ JSON-LD', () => {
    const graph = buildStructuredData('en')['@graph'] as Record<string, unknown>[];
    const faq = graph.find((node) => node['@type'] === 'FAQPage');
    const answers = (
      faq!.mainEntity as { acceptedAnswer: { text: string } }[]
    ).map((question) => question.acceptedAnswer.text);

    it('no longer says the demo answers with simulated responses', () => {
      expect(answers.join(' ')).not.toMatch(/simulated AI responses|mock data/i);
    });

    it('says the demo answers with a real model', () => {
      expect(answers.join(' ')).toMatch(/MiniMax/);
    });

    it('names the official register of notarial transaction prices', () => {
      expect(answers.join(' ')).toMatch(/Rejestr Cen Nieruchomości/);
    });

    it('keeps the seeded catalogue apart from a live listing feed', () => {
      const answer = answers.find((text) => text.includes('Rejestr Cen Nieruchomości'));
      expect(answer).toBeDefined();
      expect(answer).toMatch(/catalogue/i);
      expect(answer).toMatch(/not a live listing feed/i);
    });
  });

  describe('the message catalogues the JSON-LD is built from', () => {
    it('the English catalogue carries the same answer', () => {
      // A real model answers, and the visitor chooses which: no single
      // provider is promised (round 02).
      expect(faqAnswer('en')).toMatch(/real language model/);
      expect(faqAnswer('en')).toMatch(/choose the provider/);
      expect(faqAnswer('en')).toMatch(/Rejestr Cen Nieruchomości/);
      expect(faqAnswer('en')).not.toMatch(/simulated AI responses|mock data/i);
    });

    it('the Polish catalogue carries the same claim in Polish', () => {
      expect(faqAnswer('pl')).toMatch(/prawdziwym modelem językowym/);
      expect(faqAnswer('pl')).toMatch(/wybrać dostawcę/);
      expect(faqAnswer('pl')).toMatch(/Rejestr Cen Nieruchomości/);
      expect(faqAnswer('pl')).not.toMatch(/symulowanych odpowiedzi AI/i);
    });

    it('the Polish answer is a translation, not the English string', () => {
      expect(faqAnswer('pl')).not.toBe(faqAnswer('en'));
    });

    it('both catalogues name every provider', () => {
      for (const locale of ['en', 'pl', 'ru']) {
        const answer = faqProviderAnswer(locale);
        const overrides = PROVIDER_NAMES_BY_LOCALE[locale] ?? {};
        expect(answer).toMatch(new RegExp(`^${registryProviders().length}: `));
        for (const [key, name] of Object.entries(PROVIDER_NAMES)) {
          expect(answer).toContain(overrides[key] ?? name);
        }
      }
    });
  });

  describe('llms.txt', () => {
    it('no longer says the demo answers with simulated responses', () => {
      expect(LLMS_TXT_BASE).not.toMatch(/simulated AI responses/i);
    });

    it('says the demo answers with a real model and names the register', () => {
      expect(LLMS_TXT_BASE).toMatch(/MiniMax/);
      expect(LLMS_TXT_BASE).toMatch(/Rejestr Cen Nieruchomości/);
    });

    it('separates the live register from the missing listing feed', () => {
      expect(LLMS_TXT_BASE).toMatch(/No listing feed out of the box/i);
      expect(LLMS_TXT_BASE).toMatch(/register of notarial transaction prices, not a stream of listings/i);
    });

    it('names every provider of the backend registry', () => {
      for (const key of registryProviders()) {
        const name = PROVIDER_NAMES[key];
        expect(name).toBeDefined();
        expect(LLMS_TXT_BASE).toContain(name);
      }
    });

    it('counts the providers the backend registry holds', () => {
      const answer = llmsProviderAnswer();
      expect(answer.count).toBe(registryProviders().length);
      expect(answer.names).toHaveLength(registryProviders().length);
    });
  });

  describe('the tracked documents that state the provider count', () => {
    /**
     * Every tracked surface that states how many providers the product has.
     * The number rots the moment a provider is added — the registry grew to
     * eighteen and the documents kept saying seventeen. These are the files
     * that carried the stale number; the guard reads the registry and fails
     * on any other count.
     */
    const COUNTED_SURFACES = [
      'README.md',
      'PRODUCT.md',
      'docs/architecture/README.md',
      'docs/architecture/llm-integration.md',
      'docs/architecture/large-saas-overview.md',
      'docs/community/GROWTH_EXPERIMENTS.md',
      'docs/marketing/directory-submissions.md',
      'docs/marketing/materials.md',
      'docs/marketing/product-hunt.md',
      'docs/marketing/reddit-posts.md',
      'docs/marketing/show-hn.md',
      'docs/marketing/youtube-script.md',
    ];

    /** A dated row is a historical record, not a claim about today. */
    const DATED_ROW = /\d{4}-\d{2}-\d{2}/;

    /**
     * The provider counts a document states, ignoring its dated rows.
     *
     * The number may sit in backticks — the copy writes it as a mono data
     * value — so the backtick belongs to the match. Without it the guard read
     * `18` in a plain sentence and missed the same number written as
     * `18` providers, which is how materials.md kept its stale count.
     */
    function countClaims(text: string): number[] {
      const claims: number[] = [];
      for (const line of text.split('\n')) {
        if (DATED_ROW.test(line)) continue;
        for (const match of line.matchAll(/\b(\d+)`?\s+(?:LLM\s+)?providers\b/gi)) {
          claims.push(Number(match[1]));
        }
      }
      return claims;
    }

    it('the registry holds the providers the count names', () => {
      expect(registryProviders().length).toBeGreaterThan(0);
    });

    for (const surface of COUNTED_SURFACES) {
      it(`${surface} states the count the registry holds`, () => {
        const text = readFileSync(join(REPO_ROOT, surface), 'utf-8');
        const claims = countClaims(text);
        // A surface with no count at all would pass vacuously.
        expect(claims.length).toBeGreaterThan(0);
        for (const claim of claims) {
          expect(claim).toBe(registryProviders().length);
        }
      });
    }
  });

  describe('the deployment story', () => {
    /**
     * The landing page that says which host runs this project. The deployment
     * story rotted the same way the provider count did: the CI deploys to two
     * hosts, the documents described seven, and the host the CI actually
     * deploys — Render — was missing from the matrix that named the others.
     *
     * The guard reads the page and the workflows together, so a host that
     * enters the CI has to enter the page, and a page that names a host the
     * CI does not deploy cannot claim that it does.
     */
    const DEPLOY_INDEX = join(REPO_ROOT, 'docs/deployment/README.md');
    const DEPLOY_DIR = join(REPO_ROOT, 'docs/deployment');
    const WORKFLOWS_DIR = join(REPO_ROOT, '.github/workflows');

    /**
     * The hosts the CI deploys on its own, and the token that proves it in
     * the workflow that does it. The token is what makes this non-vacuous:
     * the page cannot claim a host by writing its name.
     */
    const CI_HOSTS: Record<string, { workflow: string; marker: string }> = {
      Render: { workflow: 'deploy.yml', marker: 'api.render.com' },
      'Self-hosted VPS (Docker)': { workflow: 'deploy-selfhosted.yml', marker: 'DEPLOY_HOST' },
    };

    /** One row of the page's "hosts at a glance" table. */
    function deploymentHosts(): { host: string; recipe: string; ci: boolean; row: string }[] {
      const text = readFileSync(DEPLOY_INDEX, 'utf-8').replace(/\r\n/g, '\n');
      const after = text.split('## The hosts at a glance')[1];
      if (!after) throw new Error('The deployment index no longer carries its host table.');
      // The table ends at the first line that is not a table row; the page
      // carries other tables further down and they are not this one.
      const lines = after.split('\n');
      const start = lines.findIndex((line) => line.startsWith('|'));
      const table: string[] = [];
      for (const line of lines.slice(start)) {
        if (!line.startsWith('|')) break;
        table.push(line);
      }
      const rows = table.filter((line) => !/^\|[\s|:-]+\|$/.test(line)).slice(1); // the header row
      return rows.map((line) => {
        const cells = line.split('|').map((cell) => cell.trim());
        return {
          host: cells[1].replace(/\*\*/g, ''),
          recipe: cells[3] ?? '',
          ci: /^\**yes/i.test(cells[4] ?? ''),
          row: line,
        };
      });
    }

    /** The workflow files that deploy something. */
    function deployWorkflows(): string[] {
      return readdirSync(WORKFLOWS_DIR).filter(
        (name) => name.startsWith('deploy') && name.endsWith('.yml')
      );
    }

    it('the page names every host, and the two the CI deploys', () => {
      const hosts = deploymentHosts();
      expect(hosts.length).toBeGreaterThanOrEqual(Object.keys(CI_HOSTS).length);
      const claimed = hosts.filter((host) => host.ci).map((host) => host.host);
      expect(claimed.sort()).toEqual(Object.keys(CI_HOSTS).sort());
    });

    it('every host the CI deploys is deployed by the workflow the page names', () => {
      for (const [host, { workflow, marker }] of Object.entries(CI_HOSTS)) {
        const path = join(WORKFLOWS_DIR, workflow);
        expect(readFileSync(path, 'utf-8')).toContain(marker);
        const row = deploymentHosts().find((entry) => entry.host === host);
        expect(row).toBeDefined();
        expect(row!.ci).toBe(true);
        expect(row!.row).toContain(workflow);
      }
    });

    it('a workflow that deploys a CI host has that host on the page', () => {
      for (const workflow of deployWorkflows()) {
        const text = readFileSync(join(WORKFLOWS_DIR, workflow), 'utf-8');
        for (const [host, { marker }] of Object.entries(CI_HOSTS)) {
          if (!text.includes(marker)) continue;
          const row = deploymentHosts().find((entry) => entry.host === host);
          expect(row).toBeDefined();
          expect(row!.ci).toBe(true);
        }
      }
    });

    it('every recipe the page links to exists', () => {
      for (const host of deploymentHosts()) {
        const links = [...host.recipe.matchAll(/\]\(([^)]+)\)/g)].map((match) => match[1]);
        if (links.length === 0) {
          // A host without a recipe has to say so — a silent gap is the rot.
          expect(host.recipe).toMatch(/no recipe/i);
          continue;
        }
        for (const link of links) {
          if (/^(https?:|#)/.test(link)) continue;
          const target = link.split('#')[0];
          expect(existsSync(join(DEPLOY_DIR, target))).toBe(true);
        }
      }
    });

    it('every recipe in the folder is on the page', () => {
      const page = readFileSync(DEPLOY_INDEX, 'utf-8');
      const recipes = readdirSync(DEPLOY_DIR).filter(
        (name) => name.endsWith('.md') && name !== 'README.md'
      );
      expect(recipes.length).toBeGreaterThan(0);
      for (const recipe of recipes) {
        expect(page).toContain(recipe);
      }
    });
  });

  describe('the canonical provider list', () => {
    /** The human-readable list the repository publishes. */
    const CANONICAL_LIST = join(REPO_ROOT, 'docs/architecture/README.md');

    /** The names as the canonical list writes them, in its order. */
    function canonicalNames(): string[] {
      const text = readFileSync(CANONICAL_LIST, 'utf-8').replace(/\r\n/g, '\n');
      const block = text.match(/Supports \d+ LLM providers with automatic fallback:\n([\s\S]*?)\n\n/);
      if (!block) throw new Error('The canonical provider list no longer names its providers.');
      return [...block[1].matchAll(/^\d+\.\s+(.+)$/gm)].map((match) => match[1].trim());
    }

    it('names as many providers as the backend registry holds', () => {
      expect(canonicalNames()).toHaveLength(registryProviders().length);
    });

    it('the developer guide carries the same list', () => {
      const guide = readFileSync(join(REPO_ROOT, 'docs/community/DEVELOPER_GUIDE.md'), 'utf-8');
      for (const name of canonicalNames()) {
        expect(guide).toContain(name);
      }
    });
  });

  describe('the BYOK table a self-hoster reads', () => {
    /**
     * The table that names the variable each provider's key goes into.
     *
     * It used to carry six of the providers the registry holds, and it was
     * not in the counted surfaces - it states no number, so a count guard
     * cannot see it. The membership assertion can: the table carries the
     * slug of every provider, and the guard reads them out of its own
     * column.
     */
    const BYOK_GUIDE = join(REPO_ROOT, 'docs/guides/local-development.md');

    /** The slugs the BYOK table names, read out of its slug column. */
    function byokSlugs(): string[] {
      const text = readFileSync(BYOK_GUIDE, 'utf-8').replace(/\r\n/g, '\n');
      const after = text.split('## Bring Your Own Key (BYOK)')[1];
      if (!after) throw new Error('The local development guide no longer carries the BYOK table.');
      const lines = after.split('\n');
      const start = lines.findIndex((line) => line.startsWith('|'));
      const table: string[] = [];
      for (const line of lines.slice(start)) {
        if (!line.startsWith('|')) break;
        table.push(line);
      }
      const rows = table.filter((line) => !/^\|[\s|:-]+\|$/.test(line)).slice(1); // the header row
      return rows.map((line) => (line.split('|')[2] ?? '').trim().replace(/`/g, ''));
    }

    it('names every provider the backend registry holds', () => {
      const slugs = byokSlugs();
      expect(slugs.length).toBeGreaterThan(0);
      for (const provider of registryProviders()) {
        expect(slugs).toContain(provider);
      }
    });

    it('carries no provider the registry does not hold', () => {
      const known = registryProviders();
      for (const slug of byokSlugs()) {
        expect(known).toContain(slug);
      }
    });
  });

  describe('the published metrics', () => {
    /**
     * The snapshot the metrics page publishes.
     *
     * It is written by `scripts/metrics/collect_metrics.py` from the
     * repository itself, so the numbers on a public surface are a reading
     * rather than a remembering. The guard is what makes that true: the
     * snapshot has to agree with the files it was collected from, or the
     * page publishes a number the code no longer supports.
     */
    const SNAPSHOT = join(process.cwd(), 'src/lib/metrics/data.json');
    const DEPLOY_INDEX = join(REPO_ROOT, 'docs/deployment/README.md');

    function snapshot(): {
      measured_at: string;
      source: string;
      product: Record<string, number>;
      community: Record<string, number | null>;
    } {
      return JSON.parse(readFileSync(SNAPSHOT, 'utf-8'));
    }

    /**
     * The rows of the deployment index's review matrix - the table that
     * says how far each recipe has been carried, and whether the CI deploys
     * it on its own.
     */
    function reviewMatrix(): { host: string; ci: boolean }[] {
      const text = readFileSync(DEPLOY_INDEX, 'utf-8').replace(/\r\n/g, '\n');
      const after = text.split('## The review matrix')[1];
      if (!after) throw new Error('The deployment index no longer carries its review matrix.');
      const lines = after.split('\n');
      const start = lines.findIndex((line) => line.startsWith('|'));
      const table: string[] = [];
      for (const line of lines.slice(start)) {
        if (!line.startsWith('|')) break;
        table.push(line);
      }
      const rows = table.filter((line) => !/^\|[\s|:-]+\|$/.test(line)).slice(1);
      return rows.map((line) => {
        const cells = line.split('|').map((cell) => cell.trim());
        return {
          host: cells[1].replace(/\*\*/g, ''),
          ci: /^\**yes/i.test(cells[4] ?? ''),
        };
      });
    }

    it('counts the providers the backend registry holds', () => {
      expect(snapshot().product.providers).toBe(registryProviders().length);
    });

    it('counts the deployment targets the deployment index names', () => {
      expect(snapshot().product.deployment_targets).toBe(reviewMatrix().length);
    });

    it('counts the deployment targets the CI deploys', () => {
      const rows = reviewMatrix();
      expect(snapshot().product.ci_deploy_targets).toBe(rows.filter((row) => row.ci).length);
    });

    it('is stamped with the moment it was measured', () => {
      expect(snapshot().measured_at).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/);
      expect(snapshot().source).toBe('scripts/metrics/collect_metrics.py');
    });

    it('the FAQ names as many deployment targets as the index holds', () => {
      for (const locale of ['en', 'pl', 'ru']) {
        expect(faqDeploymentAnswer(locale)).toMatch(
          new RegExp(`^${snapshot().product.deployment_targets}: `)
        );
      }
    });

    it('llms.txt carries the same numbers', () => {
      const product = snapshot().product;
      expect(LLMS_TXT_BASE).toContain(`**${product.providers} LLM providers**`);
      expect(LLMS_TXT_BASE).toContain(
        `**${product.deployment_targets} deployment targets**`
      );
    });

    it('the README states the same deployment count', () => {
      const readme = readFileSync(join(REPO_ROOT, 'README.md'), 'utf-8');
      const claim = readme.match(/`(\d+)` deployment targets/);

      expect(claim?.[1]).toBe(String(snapshot().product.deployment_targets));
    });

    it('the landing hero reads the count instead of writing it', () => {
      /**
       * The hero's provider count was a string in a message catalogue, and it
       * said eighteen while the registry held nineteen. The number comes from
       * the snapshot now, so no catalogue may carry a second copy of it - a
       * copy is what rots.
       */
      for (const locale of locales) {
        const catalogue = message(locale);
        const landing = catalogue.landing as Record<string, unknown>;
        const hero = landing.hero as Record<string, unknown>;

        expect(hero.statProviders).toBeUndefined();
        expect(hero.statLanguages).toBeUndefined();
      }
    });

    it('the hero reads the same snapshot the metrics page publishes', () => {
      const hero = readFileSync(
        join(process.cwd(), 'src/components/landing/hero.tsx'),
        'utf-8'
      );

      expect(hero).toContain('metrics.product.providers');
      expect(hero).toContain('metrics.product.languages');
    });
  });
});
