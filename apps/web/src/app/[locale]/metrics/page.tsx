import { getTranslations } from 'next-intl/server';

import { Ledger, LedgerRow } from '@/components/ui/ledger';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader, SectionHeader } from '@/components/ui/page-header';
import { StatTile } from '@/components/ui/stat-tile';
import { OutboundLink } from '@/components/shell/outbound-link';
import { resolveLocale } from '@/lib/format';
import { measuredOn, metrics } from '@/lib/metrics';
import { routeMetadata } from '@/lib/metadata';
import { absoluteUrl } from '@/lib/site';
import { APP_SLOTS, withUtm } from '@/lib/utm';
import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';
import { inlineJsonLd } from '@/lib/structured-data';

/**
 * /<locale>/metrics — the numbers the project publishes about itself.
 *
 * WHY THE PAGE EXISTS
 *
 * "19 LLM providers" and "deploy it your way" are the project's two claims,
 * and a claim nobody can check is a slogan. This page turns them into
 * numbers a reader can verify: the providers the backend registry holds, the
 * deployment targets the deployment index names, the ones the CI deploys
 * without a human, the recipes, the compose files, the workflows, the
 * languages - and the community's own numbers, with the day they were
 * measured on them.
 *
 * WHERE THE NUMBERS COME FROM
 *
 * The committed snapshot, `src/lib/metrics/data.json`, collected by
 * `scripts/metrics/collect_metrics.py` from the repository itself. The
 * product's numbers are the same on every machine and are asserted against
 * the files they were read from by the drift guard, so they cannot go stale.
 * The community's numbers are measured when the script runs and carry the
 * date they were measured - a number without a date is a claim, not a
 * measurement.
 *
 * THE SHAPE
 *
 * A list of measurements is a ledger: one ink rule opens it, every row is a
 * measure with its value and the file it was read from. The headline row
 * above it is four tiles - the numbers a reader came for, loud enough to
 * land on.
 */

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  return routeMetadata(locale, '/metrics', 'metrics');
}

/** The rows of the product's ledger: a measure, its value, its source. */
const PRODUCT_ROWS = [
  {
    key: 'providers',
    source: 'apps/api/models/provider_factory.py',
  },
  {
    key: 'hostedProviders',
    source: 'apps/api/models/provider_factory.py',
  },
  {
    key: 'localProviders',
    source: 'apps/api/models/provider_factory.py',
  },
  {
    key: 'providerSurfaces',
    source: 'docs/architecture/llm-integration.md',
  },
  {
    key: 'deploymentTargets',
    source: 'docs/deployment/README.md',
  },
  {
    key: 'ciDeployTargets',
    source: '.github/workflows/deploy-selfhosted.yml',
  },
  {
    key: 'deploymentRecipes',
    source: 'docs/deployment/',
  },
  {
    key: 'composeFiles',
    source: 'deploy/compose/',
  },
  {
    key: 'workflows',
    source: '.github/workflows/',
  },
  {
    key: 'languages',
    source: 'apps/web/messages/',
  },
] as const;

export default async function MetricsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const t = await getTranslations('pages.metrics');
  const product = metrics.product;
  const community = metrics.community;
  const day = measuredOn(metrics);

  const values: Record<string, number> = {
    providers: product.providers,
    hostedProviders: product.hosted_providers,
    localProviders: product.local_providers,
    providerSurfaces: product.provider_surfaces,
    deploymentTargets: product.deployment_targets,
    ciDeployTargets: product.ci_deploy_targets,
    deploymentRecipes: product.deployment_recipes,
    composeFiles: product.compose_files,
    workflows: product.workflows,
    languages: product.languages,
  };

  const { accuracy } = metrics;
  const number = new Intl.NumberFormat(resolveLocale(locale), { useGrouping: 'always' });
  const percent = new Intl.NumberFormat(resolveLocale(locale), {
    style: 'percent',
    minimumFractionDigits: 1,
  });
  const accuracyRows = [
    ['error', percent.format(accuracy.median_error)],
    ['warsaw', percent.format(accuracy.warsaw_error)],
    ['krakow', percent.format(accuracy.krakow_error)],
    ['largest', percent.format(accuracy.largest_error)],
    ['within20', percent.format(accuracy.within_20)],
    ['tested', number.format(accuracy.tested)],
    ['counties', number.format(accuracy.counties)],
  ] as const;

  /**
   * The JSON-LD of the page.
   *
   * A `Dataset`: the page publishes measured numbers, and a machine that
   * reads the page should find them as properties with a date, not as prose.
   * The community's numbers stay out of it - they are the ones that change
   * by themselves, and the site-wide document must not carry a count that
   * can rot. They are on the page with their date.
   */
  const structuredData = {
    '@context': 'https://schema.org',
    '@type': 'Dataset',
    '@id': `${absoluteUrl(`/${locale}/metrics`)}#dataset`,
    name: t('datasetName'),
    description: t('description'),
    url: absoluteUrl(`/${locale}/metrics`),
    inLanguage: locale,
    dateModified: metrics.measured_at,
    creator: {
      '@type': 'Organization',
      name: 'PropVector AI Demo',
      url: absoluteUrl('/'),
    },
    variableMeasured: PRODUCT_ROWS.map((row) => ({
      '@type': 'PropertyValue',
      name: t(`product.${row.key}`),
      value: values[row.key],
    })),
  };

  return (
    <div className={cn(pageShellClass('page', true), 'gap-10')}>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: inlineJsonLd(structuredData) }}
      />

      <PageHeader title={t('title')} description={t('description')}>
        <div className="grid grid-cols-2 gap-6 pt-2 sm:grid-cols-4">
          <StatTile
            value={product.providers}
            label={t('headline.providers')}
            hint={t('headline.providersHint')}
          />
          <StatTile
            value={product.deployment_targets}
            label={t('headline.targets')}
            hint={t('headline.targetsHint')}
          />
          <StatTile
            value={product.ci_deploy_targets}
            label={t('headline.ciTargets')}
            hint={t('headline.ciTargetsHint')}
          />
          <StatTile
            value={product.languages}
            label={t('headline.languages')}
            hint={t('headline.languagesHint')}
          />
        </div>
      </PageHeader>

      {/* The landing promises a measured accuracy and points here. */}
      <section id="accuracy" className="flex scroll-mt-16 flex-col gap-4">
        <SectionHeader title={t('accuracy.title')} description={t('accuracy.description')} />
        <Ledger>
          {accuracyRows.map(([key, value]) => (
            <LedgerRow
              key={key}
              className="grid-cols-[minmax(0,1fr)_auto] gap-x-4 lg:grid-cols-[minmax(0,1fr)_90px_minmax(0,1fr)] lg:items-center"
            >
              <span className="text-app text-foreground">{t(`accuracy.${key}`)}</span>
              <MonoAnnotation className="font-medium text-foreground">{value}</MonoAnnotation>
            </LedgerRow>
          ))}
        </Ledger>
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <OutboundLink
            outboundTarget="github"
            campaign="oss"
            slot={APP_SLOTS.accuracyMethod}
            href={withUtm(
              'https://github.com/AleksNeStu/ai-real-estate-assistant/blob/dev/docs/guides/price-register.md#how-good-the-estimates-are',
              { medium: 'app', campaign: 'oss', content: APP_SLOTS.accuracyMethod }
            )}
            className="inline-flex min-h-10 items-center text-app font-medium text-foreground underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-ring"
          >
            {t('accuracy.link')} ↗
          </OutboundLink>
          <MonoAnnotation>{accuracy.measured_on}</MonoAnnotation>
        </div>
      </section>

      <section className="flex flex-col gap-4">
        <SectionHeader title={t('product.title')} description={t('product.description')} />
        <Ledger>
          <div className="hidden gap-4 pb-2 pt-2.5 text-annot text-muted-foreground lg:grid lg:grid-cols-[minmax(0,1fr)_90px_minmax(0,1fr)]">
            <span>{t('product.columns.measure')}</span>
            <span>{t('product.columns.value')}</span>
            <span>{t('product.columns.source')}</span>
          </div>
          {PRODUCT_ROWS.map((row) => (
            <LedgerRow
              key={row.key}
              className="grid-cols-1 gap-x-4 gap-y-1.5 lg:grid-cols-[minmax(0,1fr)_90px_minmax(0,1fr)] lg:items-center"
            >
              <div className="min-w-0">
                <span className="text-app text-foreground">{t(`product.${row.key}`)}</span>
              </div>
              <div>
                <MonoAnnotation className="font-medium text-foreground">
                  {values[row.key]}
                </MonoAnnotation>
              </div>
              <div className="min-w-0">
                <MonoAnnotation className="block truncate">{row.source}</MonoAnnotation>
              </div>
            </LedgerRow>
          ))}
        </Ledger>
      </section>

      <section className="flex flex-col gap-4">
        <SectionHeader title={t('community.title')} description={t('community.description')} />
        <Ledger>
          <div className="hidden gap-4 pb-2 pt-2.5 text-annot text-muted-foreground lg:grid lg:grid-cols-[minmax(0,1fr)_90px_minmax(0,1fr)]">
            <span>{t('community.columns.measure')}</span>
            <span>{t('community.columns.value')}</span>
            <span>{t('community.columns.measured')}</span>
          </div>
          {(
            [
              ['stars', community.stars],
              ['forks', community.forks],
              ['watchers', community.watchers],
              ['openIssues', community.open_issues],
            ] as const
          ).map(([key, value]) => (
            <LedgerRow
              key={key}
              className="grid-cols-1 gap-x-4 gap-y-1.5 lg:grid-cols-[minmax(0,1fr)_90px_minmax(0,1fr)] lg:items-center"
            >
              <div className="min-w-0">
                <span className="text-app text-foreground">{t(`community.${key}`)}</span>
              </div>
              <div>
                {value === null ? (
                  <MonoAnnotation>{t('community.notMeasured')}</MonoAnnotation>
                ) : (
                  <MonoAnnotation className="font-medium text-foreground">
                    {value.toLocaleString()}
                  </MonoAnnotation>
                )}
              </div>
              <div className="min-w-0">
                <MonoAnnotation className="block truncate">
                  {value === null ? '—' : day}
                </MonoAnnotation>
              </div>
            </LedgerRow>
          ))}
        </Ledger>
      </section>

      <p className="text-annot leading-5 text-muted-foreground">{t('footer')}</p>
    </div>
  );
}
