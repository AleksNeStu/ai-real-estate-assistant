'use client';

import { useEffect, useState } from 'react';

import { getCapabilities, type DeploymentCapabilities } from '@/lib/api/capabilities';

/**
 * What this deployment can actually do.
 *
 * The answer comes from the backend and it is fetched once per page load and
 * shared by whoever asks. It is the same for every visitor - except the
 * build it carries, which only a caller on the deployment's privileged list
 * is told about. A failure is not an error state: the caller keeps its
 * optimistic rendering and the deployment simply says nothing about itself.
 *
 * THE ANSWER IS SHARED, NOT ASKED FOR AGAIN. The bar and the footer both
 * render the build, and every component that asks for the capabilities
 * mounted its own request - so a page asked twice for one answer. The
 * promise below is the one every caller waits for.
 *
 * A FAILED ANSWER IS NOT CACHED. A deployment that cannot be asked may be
 * asked again a moment later, and a cached failure would keep the whole
 * session in the dark.
 */
let shared: Promise<DeploymentCapabilities | null> | null = null;

function askTheDeployment(): Promise<DeploymentCapabilities | null> {
  if (!shared) {
    shared = getCapabilities().catch(() => {
      // The next caller asks again: an answer that never came is not an
      // answer the session may keep.
      shared = null;
      return null;
    });
  }
  return shared;
}

/**
 * Drop the shared answer.
 *
 * The cache lives as long as the module does, and a test that answers with
 * its own payload needs the previous answer out of the way.
 */
export function resetCapabilitiesCache(): void {
  shared = null;
}

export function useCapabilities(): {
  capabilities: DeploymentCapabilities | null;
  loading: boolean;
} {
  const [capabilities, setCapabilities] = useState<DeploymentCapabilities | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const result = await askTheDeployment();
        if (!cancelled) setCapabilities(result);
      } catch {
        // Without the capabilities the deployment promises nothing.
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  return { capabilities, loading };
}
