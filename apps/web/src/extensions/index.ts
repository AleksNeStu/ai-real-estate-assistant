import type { Extensions } from '@/lib/extensions';

/**
 * Nothing is added here. A distribution replaces this file with its own, so it
 * never has to change the files it shares with this repository.
 */
export const extensions: Extensions = {
  nav: { main: [], more: [] },
  publicRoutes: [],
  accountRoutes: [],
  sitemap: [],
  messages: async () => ({}),
};
