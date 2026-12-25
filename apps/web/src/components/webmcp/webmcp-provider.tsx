'use client';

import { useEffect } from 'react';
import { useLocale } from 'next-intl';

import { usePathname } from '@/i18n/navigation';
import { hasPage } from '@/lib/distribution';
import { classifyRoute } from '@/lib/public-routes';

/**
 * Offers the site's tools to an agent in the visitor's browser (WebMCP).
 *
 * Only on public routes: the account, the sign-in and the administration are
 * the person's own, and their responses also carry `Permissions-Policy:
 * tools=()`. A visitor moves between the two without a page load, so the
 * tools are taken back here as well. The tools' code is only downloaded where
 * the browser can use it.
 */
export function WebMcpProvider() {
  const locale = useLocale();
  // The tools search the catalogue, so they are where the search is.
  const isPublic = classifyRoute(usePathname()) === 'public' && hasPage('/search');

  useEffect(() => {
    const context = document.modelContext;
    if (!isPublic || !context) return;

    const controller = new AbortController();
    void (async () => {
      const { buildTools } = await import('@/lib/webmcp/tools');
      for (const tool of buildTools(locale)) {
        if (controller.signal.aborted) return;
        try {
          await context.registerTool(tool, { signal: controller.signal });
        } catch {
          // The page works without its tools: a browser that refuses one (a
          // policy, a name already taken) refuses it quietly.
        }
      }
    })();
    return () => controller.abort();
  }, [isPublic, locale]);

  return null;
}
