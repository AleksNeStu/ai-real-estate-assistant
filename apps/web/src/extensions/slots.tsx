import type { Slots } from '@/lib/extensions';

/**
 * No block is added here. A distribution replaces this file, as it does `index.ts`.
 *
 * The two are apart because `next.config.ts`, the proxy and the sitemap read
 * `index.ts` too, and a component has no business there.
 */
export const slots: Slots = {};
