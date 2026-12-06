'use client';

import { useEffect, useState } from 'react';

// Imported from the module itself, not from `@/lib/api`: many tests replace
// `@/lib/api` wholesale, and the cities are an extra the page can live without.
import { getCatalogueStats } from '@/lib/api/search';

/**
 * The cities the catalogue holds, largest first.
 *
 * The search's examples and its "not in this catalogue" sentence name real
 * places from here instead of a city the catalogue never held. A failure
 * leaves the list empty; the page then falls back to wording without names.
 */
export function useCatalogueCities(): string[] {
  const [cities, setCities] = useState<string[]>([]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const stats = await getCatalogueStats();
        if (cancelled) return;
        const names = [...(stats?.cities ?? [])]
          .filter((city) => city && city.name && city.count > 0)
          .sort((a, b) => b.count - a.count)
          .map((city) => city.name);
        setCities(names);
      } catch {
        // The examples fall back to wording without a city.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return cities;
}
