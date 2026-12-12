'use client';

import { DataSourcesView } from './data-sources-view';

/**
 * The data sources tab of the admin.
 *
 * The route file stays a route file: the view and the panels of the tab live
 * next to it, in `data-sources-view.tsx` and its siblings.
 */
export default function DataSourcesPage() {
  return <DataSourcesView />;
}
