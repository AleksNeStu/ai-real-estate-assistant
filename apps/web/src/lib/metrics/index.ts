import snapshot from './data.json';

/**
 * The numbers the project publishes about itself.
 *
 * The snapshot is a committed JSON file, written by
 * `scripts/metrics/collect_metrics.py` from the repository itself: the
 * provider count is read out of the backend's registry, the deployment count
 * out of the deployment index, and the rest out of the folders they live in.
 * A number published on a public surface has to be a reading, not a
 * remembering - see the drift guard in `public-surfaces-truth.test.ts`, which
 * fails when the snapshot stops matching the files it was collected from.
 *
 * The community's numbers - stars, forks, watchers - are the only ones that
 * change by themselves. They are measured when the script runs, stamped with
 * the date they were measured, and a measurement that could not be read is
 * `null` rather than a zero. A zero is a measurement; a missing one is not.
 */

/** What the repository holds, read off the files that hold it. */
export interface ProductMetrics {
  /** How many LLM providers the registry holds. */
  providers: number;
  /** Of them, the ones that run on the reader's own machine. */
  local_providers: number;
  /** Of them, the ones that answer over the internet with a key. */
  hosted_providers: number;
  /** How many operational surfaces a provider has to reach. */
  provider_surfaces: number;
  /** How many deployment targets the deployment index names. */
  deployment_targets: number;
  /** Of them, the ones the CI deploys without a human. */
  ci_deploy_targets: number;
  /** How many recipes the deployment folder holds. */
  deployment_recipes: number;
  /** How many compose files the deployment ships. */
  compose_files: number;
  /** How many workflows the pipeline holds. */
  workflows: number;
  /** How many languages the interface speaks. */
  languages: number;
}

/**
 * How close the price analysis gets, as `services/deed_backtest.py` measured it:
 * real sales, priced as if they had not happened yet. The errors are medians -
 * half of the estimates were at least this close to the price that was paid.
 */
export interface AccuracyMetrics {
  measured_on: string;
  /** How many sales were tested, and in how many counties. */
  tested: number;
  counties: number;
  median_error: number;
  /** The share of estimates within 20% of the price. */
  within_20: number;
  warsaw_error: number;
  krakow_error: number;
  /** The county the analysis is worst in. */
  largest_error: number;
  /** The counties of Poland, and those whose sales come without the town. */
  register_counties: number;
  counties_without_town: number;
}

/** What the platform says about the repository, on the day it was measured. */
export interface CommunityMetrics {
  stars: number | null;
  forks: number | null;
  watchers: number | null;
  open_issues: number | null;
}

export interface MetricsSnapshot {
  /** When the snapshot was collected - an ISO timestamp. */
  measured_at: string;
  /** The script that collected it. */
  source: string;
  product: ProductMetrics;
  accuracy: AccuracyMetrics;
  community: CommunityMetrics;
}

export const metrics = snapshot as unknown as MetricsSnapshot;

/** The day the snapshot was collected, in the reader's own words. */
export function measuredOn(snapshot: MetricsSnapshot = metrics): string {
  const parsed = new Date(snapshot.measured_at);
  if (Number.isNaN(parsed.getTime())) return snapshot.measured_at;
  return parsed.toISOString().slice(0, 10);
}
