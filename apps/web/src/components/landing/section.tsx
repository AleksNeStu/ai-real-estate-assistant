import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

/**
 * One section of the landing page (DESIGN.md §5): the page measure, the
 * shared gutter and the 96px step between sections.
 *
 * `reveal` brings each direct child in as it scrolls into view - the
 * heading first, then the body under it (DESIGN.md §6, the observer is
 * `RevealObserver`). It is for the blocks whose arrival means something;
 * the hero, the walkthrough and any price or limit stay still.
 */
interface SectionProps {
  id?: string;
  reveal?: boolean;
  className?: string;
  children: ReactNode;
  'aria-labelledby'?: string;
  'data-testid'?: string;
}

export function Section({ id, reveal = false, className, children, ...rest }: SectionProps) {
  return (
    <section
      id={id}
      data-reveal={reveal ? '' : undefined}
      className={cn('mx-auto w-full max-w-page px-6 pt-24', id && 'scroll-mt-16', className)}
      {...rest}
    >
      {children}
    </section>
  );
}
