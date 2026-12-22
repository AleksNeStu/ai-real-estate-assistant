'use client';

import { useEffect, type ReactNode } from 'react';
import { Minimize2 } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

/**
 * The frame every map lives in.
 *
 * Normal mode is a plain pane; expanded mode lifts the very same pane into a
 * fixed overlay that fills the window, with a header naming what the map
 * shows and a close button. The map itself is never unmounted - only the
 * container's size changes - so its tiles, view and markers survive the
 * toggle. Escape closes it and the page behind stops scrolling while it is
 * open.
 */
export interface MapShellProps {
  expanded: boolean;
  onExpandedChange: (expanded: boolean) => void;
  /** Shown in the expanded header. */
  title: string;
  ariaLabel: string;
  className?: string;
  children: ReactNode;
  /** The toolbar, anchored top-right of the map. */
  controls?: ReactNode;
  /** Legend or secondary toolbar; it anchors itself. */
  footer?: ReactNode;
  /** One-line scroll hint, shown top-left in normal mode, clear of the attribution. */
  hint?: string;
  testId?: string;
}

export function MapShell({
  expanded,
  onExpandedChange,
  title,
  ariaLabel,
  className,
  children,
  controls,
  footer,
  hint,
  testId,
}: MapShellProps) {
  const t = useTranslations('search.map');

  useEffect(() => {
    if (!expanded) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        onExpandedChange(false);
      }
    };
    document.addEventListener('keydown', onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [expanded, onExpandedChange]);

  return (
    <div
      data-testid={testId}
      data-expanded={expanded ? 'true' : 'false'}
      className={cn(
        'bg-muted/40',
        expanded
          ? 'fixed inset-0 z-[2000] flex flex-col bg-background'
          : // `isolate`: the layers of the map are counted inside it. Without it
            // its buttons lay over the open menu and the cookie notice.
            cn('relative isolate overflow-hidden', className ?? 'h-full w-full')
      )}
    >
      {expanded ? (
        <div className="flex h-12 shrink-0 items-center justify-between gap-3 border-b border-border bg-background px-4">
          <span className="truncate text-body font-semibold text-foreground">{title}</span>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={() => onExpandedChange(false)}
            aria-label={t('exitFullscreen')}
            title={t('exitFullscreen')}
            data-testid="map-collapse"
          >
            <Minimize2 className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      ) : null}

      <div
        className={cn('relative', expanded ? 'min-h-0 flex-1' : 'h-full w-full')}
        role="application"
        aria-label={ariaLabel}
      >
        {children}
        {controls}
        {footer}
        {hint && !expanded ? (
          <div className="pointer-events-none absolute left-4 top-4 z-[900] hidden rounded-md border border-border bg-popover px-2.5 py-1 text-annot leading-4 text-muted-foreground shadow-sm md:block">
            {hint}
          </div>
        ) : null}
      </div>
    </div>
  );
}

export default MapShell;
