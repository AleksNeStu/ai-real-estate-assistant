/** The constants the search route and its panes share. */

/** The label of a sort, in the catalogue's own words. */
export const SORT_LABEL_KEY: Record<string, string> = {
  relevance: 'sortOptions.relevance',
  price: 'sortOptions.price',
  price_per_sqm: 'sortOptions.pricePerSqm',
  area_sqm: 'sortOptions.area',
  year_built: 'sortOptions.yearBuilt',
};

export const CONTROL_CLASS =
  'h-9 w-full rounded-md border border-input bg-background px-2.5 text-label text-foreground';
export const MONO_CONTROL_CLASS = `${CONTROL_CLASS} font-mono`;
export const LABEL_CLASS = 'text-annot font-medium text-foreground';

/**
 * How many results one page of the ledger holds.
 *
 * The search is a ranked list, so "the next page" is "more of the same
 * ranking": asking for a longer list answers with the rows the short list
 * left out. The page starts at twenty rows and grows by twenty at a time,
 * up to the ceiling - a catalogue of a hundred thousand deeds is not read
 * in one screen, and the visitor is never asked to.
 */
export const RESULTS_PAGE_SIZE = 20;
export const RESULTS_MAX = 100;

/**
 * The width at which the panes stand side by side.
 *
 * The same breakpoint the layout uses (`lg`): under it the panes are one
 * column, over it they are three.
 */
export const DESKTOP_WIDTH = 1024;
