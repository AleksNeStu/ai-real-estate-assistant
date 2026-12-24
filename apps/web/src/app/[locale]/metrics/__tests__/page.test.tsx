import { renderToStaticMarkup } from 'react-dom/server';

import { metrics } from '@/lib/metrics';
import { generateMetadata, default as MetricsPage } from '../page';

/**
 * The metrics page.
 *
 * The page is the project's answer to "what is this, in numbers?" — the
 * providers the backend registry holds, the deployment targets the index
 * names, and the community's own numbers with the day they were measured.
 *
 * A number published on a public surface rots the moment the code moves, so
 * the page is only worth what its numbers are worth. These tests hold three
 * things: the page renders the numbers it was given, it says when they were
 * measured, and a measurement that could not be read is never shown as a
 * zero.
 */

jest.mock('@/lib/metrics', () => ({
  __esModule: true,
  metrics: {
    measured_at: '2026-12-13T11:57:35+00:00',
    source: 'scripts/metrics/collect_metrics.py',
    product: {
      providers: 19,
      local_providers: 2,
      hosted_providers: 17,
      provider_surfaces: 9,
      deployment_targets: 8,
      ci_deploy_targets: 3,
      deployment_recipes: 7,
      compose_files: 5,
      workflows: 7,
      languages: 9,
    },
    accuracy: {
      measured_on: '2026-12-24',
      tested: 25297,
      counties: 167,
      median_error: 0.158,
      within_20: 0.594,
      warsaw_error: 0.096,
      krakow_error: 0.126,
      largest_error: 0.285,
      register_counties: 380,
      counties_without_town: 141,
    },
    community: {
      stars: 332,
      forks: 119,
      watchers: 6,
      open_issues: 1,
    },
  },
  measuredOn: (snapshot: { measured_at: string }) => snapshot.measured_at.slice(0, 10),
}));

// The metadata helper and the page read the message catalogue through
// next-intl, whose server build is ESM and cannot be loaded by the test
// runtime. The mock returns the key, so the test reads the numbers in the
// markup and the keys in the assertions about the copy.
jest.mock('next-intl/server', () => ({
  getTranslations: jest.fn(async () => Object.assign((key: string) => key, { has: () => false })),
  setRequestLocale: () => undefined,
}));

async function renderPage() {
  return renderToStaticMarkup(await MetricsPage({ params: Promise.resolve({ locale: 'en' }) }));
}

/** The JSON-LD the page publishes. */
function structuredData(html: string): Record<string, unknown> {
  const match = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/);
  if (!match) throw new Error('The page publishes no structured data.');
  return JSON.parse(match[1]) as Record<string, unknown>;
}

describe('the metrics page', () => {
  it('names its own canonical', async () => {
    const metadata = await generateMetadata({
      params: Promise.resolve({ locale: 'en' }),
    });

    const alternates = metadata.alternates as {
      canonical?: string;
      languages?: Record<string, string>;
    };
    expect(alternates.canonical).toBe('https://demo.propvectorai.com/en/metrics');
    expect(alternates.languages?.pl).toBe('https://demo.propvectorai.com/pl/metrics');
  });

  it('shows the provider count and the deployment target count', async () => {
    const html = await renderPage();

    expect(html).toContain(String(metrics.product.providers));
    expect(html).toContain(String(metrics.product.deployment_targets));
    expect(html).toContain(String(metrics.product.ci_deploy_targets));
  });

  it('publishes the numbers as a dataset with the day they were measured', async () => {
    const html = await renderPage();
    const data = structuredData(html);

    expect(data['@type']).toBe('Dataset');
    expect(data.dateModified).toBe(metrics.measured_at);

    const measured = data.variableMeasured as { name: string; value: number }[];
    const providers = measured.find((row) => row.name.endsWith('providers'));
    expect(providers?.value).toBe(metrics.product.providers);
  });

  it('explains the accuracy where the landing points, the worst county too', async () => {
    const html = await renderPage();
    const section = html.split('id="accuracy"')[1]?.split('</section>')[0] ?? '';

    for (const figure of ['25,297', '167', '15.8%', '9.6%', '12.6%', '28.5%', '2026-12-24']) {
      expect(section).toContain(figure);
    }
  });

  it('shows the community numbers with the day they were measured', async () => {
    const html = await renderPage();

    expect(html).toContain('332');
    expect(html).toContain('2026-12-13');
  });

  it('never shows an unmeasured number as a zero', async () => {
    const stars = metrics.community.stars;
    metrics.community.stars = null;
    try {
      const html = await renderPage();

      expect(html).toContain('notMeasured');
      expect(html).not.toContain('>0<');
    } finally {
      metrics.community.stars = stars;
    }
  });
});
