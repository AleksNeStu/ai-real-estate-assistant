'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

export type SearchViewMode = 'list' | 'map';

const WIDE_QUERY = '(min-width: 1024px)';

/** True from the `lg` breakpoint up, where the three panes stand side by side. */
export function useWideViewport(): boolean {
  const [wide, setWide] = useState(true);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const query = window.matchMedia(WIDE_QUERY);
    const apply = () => setWide(query.matches);
    apply();
    query.addEventListener('change', apply);
    return () => query.removeEventListener('change', apply);
  }, []);

  return wide;
}

/** The switch between the results list and the map. */
export function SearchViewModeToggle({
  viewMode,
  onChange,
  className,
}: {
  viewMode: SearchViewMode;
  onChange: (mode: SearchViewMode) => void;
  className?: string;
}) {
  const t = useTranslations('search');
  const modes: SearchViewMode[] = ['list', 'map'];

  return (
    <div
      className={cn(
        'inline-flex rounded-md border border-border p-0.5',
        className
      )}
      role="group"
      aria-label={t('view.label')}
    >
      {modes.map((mode) => (
        <Button
          key={mode}
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => onChange(mode)}
          className={[
            'h-auto rounded-sm px-2.5 py-1 text-annot',
            viewMode === mode
              ? 'bg-muted font-medium text-foreground'
              : 'font-normal text-muted-foreground',
          ].join(' ')}
          aria-pressed={viewMode === mode}
          aria-label={t(`view.${mode}`)}
        >
          {t(`view.${mode}`)}
        </Button>
      ))}
    </div>
  );
}
