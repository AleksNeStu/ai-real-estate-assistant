'use client';

import { Maximize2, Minimize2, Minus, Plus, Scan } from 'lucide-react';
import { type ReactNode } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

export interface MapZoomControlsProps {
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFitAll: () => void;
  /** Omit both to hide the expand button (a map with no shell). */
  expanded?: boolean;
  onToggleExpand?: () => void;
  className?: string;
  /** The prefix of the buttons' test handles; one per map. */
  testIdPrefix?: string;
  /** More buttons of the same column (the search map's filters). */
  children?: ReactNode;
}

/**
 * The toolbar of every map: zoom, show everything, fill the window.
 *
 * One column, one icon per action, whichever page the map is on.
 */
export function MapZoomControls({
  onZoomIn,
  onZoomOut,
  onFitAll,
  expanded = false,
  onToggleExpand,
  className,
  testIdPrefix = 'map',
  children,
}: MapZoomControlsProps) {
  const t = useTranslations('search.mapControls');
  const tMap = useTranslations('search.map');

  return (
    <div
      className={cn('absolute top-4 right-4 z-[1000] flex flex-col gap-2', className)}
      role="group"
      aria-label={t('controls')}
    >
      <div className="flex flex-col rounded-lg border border-border bg-background shadow-sm">
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={onZoomIn}
          className="rounded-b-none"
          aria-label={t('zoomIn')}
          title={t('zoomIn')}
          data-testid={`${testIdPrefix}-zoom-in`}
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={onZoomOut}
          className="rounded-t-none"
          aria-label={t('zoomOut')}
          title={t('zoomOut')}
          data-testid={`${testIdPrefix}-zoom-out`}
        >
          <Minus className="h-4 w-4" aria-hidden="true" />
        </Button>
      </div>

      <Button
        type="button"
        variant="outline"
        size="icon"
        onClick={onFitAll}
        className="bg-background shadow-sm"
        aria-label={t('fitBounds')}
        title={t('fitAll')}
        data-testid={`${testIdPrefix}-fit`}
      >
        <Scan className="h-4 w-4" aria-hidden="true" />
      </Button>

      {onToggleExpand ? (
        <Button
          type="button"
          variant="outline"
          size="icon"
          onClick={onToggleExpand}
          className="bg-background shadow-sm"
          aria-label={expanded ? tMap('collapse') : tMap('expand')}
          aria-pressed={expanded}
          title={expanded ? tMap('collapse') : tMap('expand')}
          data-testid={`${testIdPrefix}-expand`}
        >
          {expanded ? (
            <Minimize2 className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Maximize2 className="h-4 w-4" aria-hidden="true" />
          )}
        </Button>
      ) : null}
      {children}
    </div>
  );
}

export default MapZoomControls;
