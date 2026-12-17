/**
 * The shapes the data sources tab carries between its parts.
 *
 * The tab is split into the view and the panels of the import chain; these
 * are the two types that travel between them.
 */

export interface ErrorStateValue {
  message: string;
  requestId?: string;
}

export interface SheetInfo {
  name: string;
  rowCount: number;
}
