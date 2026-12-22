import type { ElementType, ReactNode } from 'react';

import { cn } from '@/lib/utils';

/**
 * The column every application page sits in (DESIGN.md §5).
 *
 * One measure, one gutter, one vertical rhythm. The gutter is the top bar's
 * own, so on a `page` route the first word starts under the logo; the title
 * starts at the same height on every route; and the column always reaches
 * the bottom of the window, so the footer never floats half-way up a short
 * page. A page never writes its own `max-w-*` and padding - it picks a
 * measure here.
 *
 * Two shapes:
 * - a **panel** (the default) is an instrument: a `PageBand` with the title
 *   across the top, then panes that run to the edges of the measure and draw
 *   their own rules (filters, results, a sidebar). Each pane keeps the
 *   gutter itself (`PAGE_PANE`).
 * - a **document** (`padded`) is a single padded column: settings, a
 *   listing, a legal text.
 */
export type PageMeasure = 'page' | 'app' | 'read';

const MEASURE: Record<PageMeasure, string> = {
  page: 'max-w-page',
  app: 'max-w-app',
  read: 'max-w-read',
};

/** The gutter and the vertical step of a pane inside a panel page. */
export const PAGE_PANE = 'px-6 py-6';

export function pageShellClass(measure: PageMeasure, padded = false) {
  return cn(
    'mx-auto flex min-h-[calc(100vh-var(--topbar-h))] w-full flex-col',
    MEASURE[measure],
    padded && 'px-6 pt-8 pb-16'
  );
}

interface PageShellProps {
  measure: PageMeasure;
  padded?: boolean;
  /** The element the column renders as (default `div`). */
  as?: ElementType;
  className?: string;
  children: ReactNode;
  id?: string;
  role?: string;
  'aria-labelledby'?: string;
  'aria-busy'?: boolean;
  'data-testid'?: string;
}

export function PageShell({
  measure,
  padded = false,
  as: Component = 'div',
  className,
  children,
  ...rest
}: PageShellProps) {
  return (
    <Component className={cn(pageShellClass(measure, padded), className)} {...rest}>
      {children}
    </Component>
  );
}

/** The band across the top of a panel page: the title, its lede, its action. */
export const PAGE_BAND = 'border-b border-border px-6 pb-5 pt-8';

export function PageBand({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return <div className={cn(PAGE_BAND, className)}>{children}</div>;
}

/**
 * A second band of a page, under its shell: the same measure and gutter,
 * opened by a rule. The shell already fills the window, so the band does not.
 */
export const PAGE_SECTION = 'mx-auto w-full max-w-page border-t border-border px-6 pb-16 pt-12';
