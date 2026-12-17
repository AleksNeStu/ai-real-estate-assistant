'use client';

import { Maximize2, Minimize2, MapPin, Minus, Plus } from 'lucide-react';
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
}

/** The zoom, fit and expand buttons of a map without filters. */
export function MapZoomControls({
  onZoomIn,
  onZoomOut,
  onFitAll,
  expanded = false,
  onToggleExpand,
  className,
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
          data-testid="city-map-zoom-in"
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
          data-testid="city-map-zoom-out"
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
        data-testid="city-map-fit"
      >
        <MapPin className="h-4 w-4" aria-hidden="true" />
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
          data-testid="city-map-expand"
        >
          {expanded ? (
            <Minimize2 className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Maximize2 className="h-4 w-4" aria-hidden="true" />
          )}
        </Button>
      ) : null}
    </div>
  );
}

export default MapZoomControls;
