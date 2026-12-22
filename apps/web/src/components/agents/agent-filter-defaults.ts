/**
 * The directory's opening view, shared by the server that reads it first and
 * the browser that asks for every other one. It lives outside the client
 * component: a server module that imports a value from one gets a reference
 * instead of the value.
 */

/** How many agents the directory reads at once. The catalogue is a demo one. */
export const AGENT_CATALOGUE_SIZE = 100;

/** The order the directory opens in. */
export const DEFAULT_AGENT_SORT = 'rating' as const;
