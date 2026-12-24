import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

import { locales } from '../../i18n/config';
import { LLMS_TXT_BASE } from '../llms-txt';

/**
 * The public surfaces — the FAQ of the landing (its JSON-LD is built from the
 * same strings) and llms.txt — have to agree with what the deployment actually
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

/** The other ways a document writes the same provider. */
const OTHER_SPELLINGS: Record<string, RegExp> = {
  google: /^Google (\(Gemini\)|Gemini)$/,
  grok: /^Grok \(xAI\)$/,
  zai: /^(Z\.ai|ZAI) \(Zhipu\)$/,
  moonshot: /^Moonshot \(Kimi\)$/,
  together: /^Together$/,
  fireworks: /^Fireworks$/,
  huggingface: /^Hugging Face$/,
  ollama: /^Ollama( \(.+\))?$/,
  local: /\bOpenAI-\S+|^Local runtime$/,
};

/** The provider a written name means; a name nobody knows comes back as written. */
function slugOf(name: string): string {
  const known = Object.keys(PROVIDER_NAMES).find(
    (slug) => PROVIDER_NAMES[slug] === name || OTHER_SPELLINGS[slug]?.test(name)
  );
  return known ?? `unknown: ${name}`;
}

/** The names in a sentence that lists them, in any of the catalogue languages. */
function splitNames(list: string): string[] {
  return list
    .split(/,\s*(?:and\s+)?|\s+(?:and|und|y|et|e|oraz|и|ve|та)\s+/)
    .map((name) => name.trim())
    .filter(Boolean);
}

/**
 * The provider lists a text writes out as a sentence.
 *
 * Every such list starts with OpenAI and ends with the sentence, the bracket
 * or the table cell it stands in. Five names make a list: "OpenAI, Anthropic
 * or Google" is an example, not a roster.
 */
function proseLists(text: string): string[][] {
  return [...text.matchAll(/OpenAI, (?:\([^)]*\)|Z\.ai|[^.()|])+/g)]
    .map((match) => splitNames(match[0]))
    .filter((names) => names.length >= 5);
}

function message(locale: string): Record<string, unknown> {
  const raw = JSON.parse(readFileSync(join(MESSAGES_DIR, `${locale}.json`), 'utf-8')) as Record<
    string,
    unknown
  >;
  return raw;
}

/** The landing's answer to "is the live demo real?" - the FAQPage carries the same string. */
function faqAnswer(locale: string): string {
  const landing = message(locale).landing as { faq: Record<string, string> };
  return landing.faq.a7;
}

/** The body rows of the first table after a heading, as cells. */
function tableAfter(path: string, heading: string): string[][] {
  const after = readFileSync(join(REPO_ROOT, path), 'utf-8')
    .replace(/\r\n/g, '\n')
    .split(`${heading}\n`)[1];
  if (!after) throw new Error(`${path} no longer carries "${heading}".`);
  const lines = after.split('\n');
  const rest = lines.slice(lines.findIndex((line) => line.startsWith('|')));
  const end = rest.findIndex((line) => !line.startsWith('|'));
  return rest.slice(2, end === -1 ? undefined : end).map((line) =>
    line
      .split('|')
      .slice(1, -1)
      .map((cell) => cell.trim())
  );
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

    it('keeps the seeded catalogue apart from a live listing feed, and counts neither', () => {
      expect(faqAnswer('en')).toMatch(/seeded catalogue/);
      expect(faqAnswer('en')).toMatch(/not a live listing feed/);
      // The size of the catalogue belongs to the deployment: a number written
      // into nine catalogues said 250 while the demo served 750.
      for (const locale of locales) expect(faqAnswer(locale)).not.toMatch(/\b250\b/);
    });

    it('promises no thousands of listings in any language', () => {
      const claim =
        /thousands of|tysiące ofert|тысяч|tausende|miles de anuncios|migliaia di annunci|milhares de anúncios|binlerce ilan|тисяч/i;
      for (const locale of locales) {
        const { search } = message(locale).pages as { search?: { description?: string } };
        expect(search?.description ?? '').not.toMatch(claim);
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
      expect(LLMS_TXT_BASE).toMatch(
        /register of notarial transaction prices, not a stream of listings/i
      );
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
      'docs/architecture/README.md',
      'docs/architecture/llm-integration.md',
      'docs/architecture/large-saas-overview.md',
      'docs/guides/local-development.md',
    ];

    /** The counts a document may spell out. A smaller one is ordinary prose. */
    const NUMBER_WORDS = [
      'ten',
      'eleven',
      'twelve',
      'thirteen',
      'fourteen',
      'fifteen',
      'sixteen',
      'seventeen',
      'eighteen',
      'nineteen',
      'twenty',
    ];

    /**
     * "19 providers", "19 LLM providers", "nineteen lazy-loaded provider modules".
     * The singular counts only before a noun: "5 seconds per provider" is no count.
     */
    const COUNT_CLAIM = new RegExp(
      `\\b(\\d+|${NUMBER_WORDS.join('|')})\`?\\s+(?:[a-z][\\w-]*\\s+){0,3}?` +
        '(?:providers\\b|provider\\s+(?:modules|classes|slugs|integrations|backends)\\b)',
      'gi'
    );

    /** A dated row is a historical record, not a claim about today. */
    const DATED_ROW = /\d{4}-\d{2}-\d{2}/;

    /**
     * The provider counts a document states, ignoring its dated rows.
     *
     * The number may sit in backticks — the copy writes it as a mono data
     * value — so the backtick belongs to the match. Without it the guard read
     * `18` in a plain sentence and missed the same number written as
     * `18` providers, which is how materials.md kept its stale count.
     *
     * The text is read whole and not line by line: a sentence wraps.
     */
    function countClaims(text: string): number[] {
      const undated = text
        .split('\n')
        .map((line) => (DATED_ROW.test(line) ? '|' : line))
        .join('\n');
      return [...undated.matchAll(COUNT_CLAIM)].map((match) => {
        const word = NUMBER_WORDS.indexOf(match[1].toLowerCase());
        return word === -1 ? Number(match[1]) : word + 10;
      });
    }

    it.each([
      ['16 providers', [16]],
      ['`16` LLM providers', [16]],
      ['16 provider modules', [16]],
      ['16 lazy-loaded provider modules', [16]],
      ['Sixteen providers are wired', [16]],
      ['with 16\nproviders', [16]],
      ['a 5 s budget per provider', []],
      ['| 2026-01-01 | 16 providers |', []],
    ])('reads the count out of "%s"', (text, claims) => {
      expect(countClaims(text)).toEqual(claims);
    });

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
     * story rotted the same way the provider count did: the host the CI
     * actually deployed was missing from the matrix that named the others.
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

    it('the page names every host, and the one the CI deploys', () => {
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

  describe('every list of provider names names the registry', () => {
    /**
     * A count says how many, never which: a list with one name swapped for
     * another still counts right. Each list is read into slugs and compared
     * with the registry, so a missing, a wrong and a doubled name all fail,
     * and the failure names it.
     */
    const read = (path: string) => readFileSync(join(REPO_ROOT, path), 'utf-8');

    function expectTheRegistry(names: string[]) {
      expect(names.map(slugOf).sort()).toEqual(registryProviders().sort());
    }

    it.each([
      ['README.md', 1],
      ['docs/development/DEVELOPER_GUIDE.md', 1],
      ['apps/web/src/lib/llms-txt.ts', 4],
    ])('%s', (path, lists) => {
      const found = proseLists(read(path));
      expect(found).toHaveLength(lists);
      found.forEach(expectTheRegistry);
    });

    it.each([...locales])('the %s message catalogue, wherever it lists them', (locale) => {
      proseLists(JSON.stringify(message(locale), null, 1)).forEach(expectTheRegistry);
    });

    it('the numbered list of docs/architecture/README.md', () => {
      const block = read('docs/architecture/README.md').match(
        /Supports \d+ LLM providers with automatic fallback:\s+((?:\d+\. .+\s+)+)/
      );
      expectTheRegistry(
        [...(block?.[1] ?? '').matchAll(/^\d+\.\s+(.+)$/gm)].map((m) => m[1].trim())
      );
    });

    it('the sample output of docs/architecture/llm-integration.md', () => {
      const sample = read('docs/architecture/llm-integration.md').match(
        /list_providers\(\)\n((?:#.*\n)+)/
      );
      const slugs = [...(sample?.[1] ?? '').matchAll(/'([a-z0-9_]+)'/g)].map((m) => m[1]);
      expect(slugs.sort()).toEqual(registryProviders().sort());
    });

    // The two tables carry the name and the slug side by side, and a row whose
    // name belongs to another provider sends the reader to the wrong key.
    it.each([
      ['docs/guides/local-development.md', '### Supported Providers'],
      ['docs/architecture/llm-integration.md', '## Supported Providers'],
    ])('the table of %s', (path, heading) => {
      const rows = tableAfter(path, heading);
      expect(rows.map((row) => row[1].replace(/`/g, '')).sort()).toEqual(
        registryProviders().sort()
      );
      for (const [name, slug] of rows) {
        expect(`${name}: ${slugOf(name)}`).toBe(`${name}: ${slug.replace(/`/g, '')}`);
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

    it('counts the languages the interface has', () => {
      expect(snapshot().product.languages).toBe(locales.length);
    });

    it('every surface that counts the languages counts all of them', () => {
      expect(LLMS_TXT_BASE).toContain(`### Languages (${locales.length})`);
      const languages = LLMS_TXT_BASE.match(/A: (\d+) — (English, [^.]+)\./);
      expect(Number(languages?.[1])).toBe(locales.length);
      expect(languages?.[2].split(', ')).toHaveLength(locales.length);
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

    it('llms.txt carries the same numbers', () => {
      const product = snapshot().product;
      expect(LLMS_TXT_BASE).toContain(`**${product.providers} LLM providers**`);
      expect(LLMS_TXT_BASE).toContain(`**${product.deployment_targets} deployment targets**`);
    });

    it('the README states the same deployment count', () => {
      const readme = readFileSync(join(REPO_ROOT, 'README.md'), 'utf-8');
      const claim = readme.match(/`(\d+)` deployment targets/);

      expect(claim?.[1]).toBe(String(snapshot().product.deployment_targets));
    });
  });
});
