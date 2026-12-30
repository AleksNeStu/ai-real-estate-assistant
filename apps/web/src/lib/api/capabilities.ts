/**
 * Deployment capabilities API.
 *
 * The interface must not promise what the deployment cannot do: the sign-in
 * page renders an OAuth button only for a provider the backend says is
 * configured, and the footer states plainly when e-mail is not actually sent.
 *
 * Whether a model answers and whether the catalogue is the seeded one are two
 * facts, published apart. The ingestion keys say what the deployment can
 * read, so a page never offers a file it would refuse.
 */

import { getApiUrl, buildHeaders, safeFetch, handleResponse } from './client';

export interface DeploymentCapabilities {
  auth: {
    jwt_enabled: boolean;
    /** True means an anonymous visitor gets a synthetic user. */
    demo_user_bypass: boolean;
    oauth: {
      google: boolean;
      apple: boolean;
      /** Absent on a deployment older than the provider: read as false. */
      github?: boolean;
      microsoft?: boolean;
      linkedin?: boolean;
    };
    /** Passwordless sign-in by an e-mailed link; only with a real mail transport. */
    magic_link?: boolean;
    /** Set: the forms that send a letter ask for a solved challenge. */
    challenge_site_key?: string | null;
  };
  email: {
    /** False means a dummy mail service is in place — nothing is ever sent. */
    enabled: boolean;
    provider: string;
  };
  llm: {
    /**
     * "provider": a model answers. "none": the deployment has no key and no
     * local model, so the interface says so before a question is typed.
     * "test-double": the automated tests, where every answer is one sentence.
     */
    mode: 'provider' | 'none' | 'test-double';
    /** Who answers an anonymous visitor; empty when nobody does. */
    provider: string;
    model: string;
    /**
     * The providers an anonymous visitor may put first: the deployment's
     * free cascade, buildable now. Absent or empty means no choice.
     */
    choices?: ProviderChoice[];
    /**
     * The providers a visitor may answer with on their own key. Absent or
     * empty means the deployment has it switched off.
     */
    own_key_providers?: { id: string; label: string }[];
  };
  data: {
    /** True means the catalogue of the deployment is the seeded demo one. */
    demo_data_mode: boolean;
  };
  /**
   * What the deployment can read into the catalogue.
   *
   * The keys are absent when the deployment answers without them, so every
   * reader treats a missing key as "the deployment has not said".
   */
  ingest?: {
    /**
     * The file extensions this deployment can read into the catalogue.
     *
     * A format whose reader is not installed fails at the read, so the
     * interface offers only what the deployment can open.
     */
    formats: string[];
    /** True means a spreadsheet can be read. */
    excel: boolean;
    /**
     * True means this deployment holds the official register, false means it
     * holds none, and null means the deployment could not be asked.
     *
     * The register is read from the sales the ingest stored, so a deployment
     * that stored none of them cannot read it and the interface does not
     * offer it. A deployment that could not be asked is not the same fact as
     * a deployment that holds none, so the answer keeps the difference.
     */
    register: boolean | null;
  };
  lead_capture: {
    /** The waitlist may only promise an e-mail when one can be sent. */
    waitlist_enabled: boolean;
  };
  observability: {
    error_tracking: boolean;
  };
  /**
   * The build this deployment is running.
   *
   * Present only for a caller on the deployment's privileged list - the
   * backend publishes it to nobody else, so an ordinary visitor gets no
   * `build` key at all and the interface has nothing to show.
   */
  build?: {
    /** The commit the images were built from. */
    sha?: string;
    /** When the images were built. */
    built_at?: string;
    /** The run that rolled this build onto the server. */
    deploy_run_id?: string;
    /** Where the commit lives. */
    commit_url?: string;
    /** Where the deploy run lives. */
    deploy_url?: string;
  };
}

/** One provider a visitor may choose, with where it answers from. */
export interface ProviderChoice {
  id: string;
  label: string;
  region: 'aggregator' | 'eu' | 'us' | 'cn' | 'local' | 'other';
}

/**
 * The answer, asked once and shared by everyone who asks while it is on its
 * way.
 *
 * Four surfaces want it - the footer, the account gate, the waitlist form and
 * the sign-in screens - and each of them used to ask on its own, so a single
 * page load carried the same question twice and sometimes three times.
 *
 * The answer is shared while the request is in flight and released when it
 * arrives: a caller that asks later asks again, and the deployment is free to
 * answer differently. The answer is kept in the browser only - the backend
 * publishes the build block to a caller on the deployment's privileged list
 * and to nobody else, so a cache that outlived a request on the server would
 * hand the build metadata of one visitor to the next.
 */
let pending: Promise<DeploymentCapabilities> | null = null;

/**
 * Read what this deployment can actually do.
 *
 * The caller decides what to do when the request itself fails: a network
 * error must not hide the UI, it must only keep the optimistic rendering.
 */
export async function getCapabilities(): Promise<DeploymentCapabilities> {
  if (typeof window === 'undefined') {
    return askTheDeployment();
  }
  if (!pending) {
    const request = askTheDeployment();
    pending = request;
    // A failed question is not kept: the next caller asks again.
    request
      .catch(() => undefined)
      .finally(() => {
        if (pending === request) pending = null;
      });
  }
  return pending;
}

async function askTheDeployment(): Promise<DeploymentCapabilities> {
  const response = await safeFetch(`${getApiUrl()}/capabilities`, {
    method: 'GET',
    headers: {
      ...buildHeaders(),
    },
  });
  return handleResponse<DeploymentCapabilities>(response);
}
