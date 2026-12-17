'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { OutboundLink } from '@/components/shell/outbound-link';
import { getRepoMeta } from '@/lib/api/meta';
import { withUtm, type UtmMedium } from '@/lib/utm';
import { cn } from '@/lib/utils';

export const REPO_URL = 'https://github.com/AleksNeStu/ai-real-estate-assistant';

// One request per page load, shared by every star button on the page.
let pending: Promise<number | null> | null = null;

function loadStars(): Promise<number | null> {
  if (!pending) {
    pending = getRepoMeta()
      .then((meta) => meta.stars)
      .catch(() => null);
  }
  return pending;
}

/** For tests. */
export function resetStarCache(): void {
  pending = null;
}

export function formatStars(count: number): string {
  if (count < 1000) return String(count);
  const k = count / 1000;
  return `${k >= 10 ? Math.round(k) : k.toFixed(1).replace(/\.0$/, '')}k`;
}

function StarIcon() {
  return (
    <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" fill="currentColor">
      <path d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z" />
    </svg>
  );
}

export interface GitHubStarButtonProps {
  slot: string;
  medium: UtmMedium;
  /** `compact` is the top-bar size; `default` sits next to a page's actions. */
  size?: 'compact' | 'default';
  className?: string;
}

/**
 * Star the repository, with the live count in mono.
 *
 * A quiet, secondary control: the one teal action of the screen stays the
 * product itself (DESIGN.md §7).
 */
export function GitHubStarButton({
  slot,
  medium,
  size = 'default',
  className,
}: GitHubStarButtonProps) {
  const t = useTranslations('shell.star');
  const [stars, setStars] = useState<number | null>(null);

  useEffect(() => {
    let alive = true;
    void loadStars().then((count) => {
      if (alive) setStars(count);
    });
    return () => {
      alive = false;
    };
  }, []);

  return (
    <OutboundLink
      outboundTarget="github.com"
      campaign="oss"
      slot={slot}
      href={withUtm(REPO_URL, { medium, campaign: 'oss', content: slot })}
      target="_blank"
      rel="noopener noreferrer"
      data-testid="github-star"
      className={cn(
        'inline-flex items-center overflow-hidden rounded-md border border-border text-foreground transition-colors hover:bg-accent focus-visible:outline-2 focus-visible:outline-ring',
        size === 'compact' ? 'h-8 text-label' : 'h-10 text-app',
        className,
      )}
    >
      <span className={cn('flex items-center gap-1.5 font-medium', size === 'compact' ? 'px-2.5' : 'px-3.5')}>
        <StarIcon />
        {/* The top bar hides this label when it has no room for it; the
            name of the link stays for the assistive technology. */}
        <span data-star-label="">{t('star')}</span>
      </span>
      {stars !== null && (
        <span
          className={cn(
            'flex h-full items-center border-l border-border font-mono text-muted-foreground',
            size === 'compact' ? 'px-2' : 'px-3',
          )}
        >
          {formatStars(stars)}
        </span>
      )}
      {/* The accessible name starts with the visible text ("Star 329") and
          then says where it goes - WCAG 2.5.3, label in name. */}
      <span className="sr-only">{stars === null ? t('srSuffix') : t('srSuffixCount')}</span>
    </OutboundLink>
  );
}
