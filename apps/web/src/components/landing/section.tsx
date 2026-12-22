import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

/**
 * One section of the landing page (DESIGN.md §5, A6): a ground that runs edge
 * to edge, and inside it the page measure, the shared gutter and one vertical
 * step. The grounds alternate, so the page reads as blocks and not as one
 * long list: `page`, `band`, and once - for the comparison the page turns on -
 * `inverse`.
 *
 * `reveal` brings each direct child in as it scrolls into view - the
 * heading first, then the body under it (DESIGN.md §6, the observer is
 * `RevealObserver`). It is for the blocks whose arrival means something;
 * the hero, the walkthrough and any price or limit stay still.
 */
interface SectionProps {
  id?: string;
  tone?: 'page' | 'band' | 'inverse' | 'hero';
  reveal?: boolean;
  className?: string;
  children: ReactNode;
  'aria-labelledby'?: string;
  'data-testid'?: string;
}

const GROUND = {
  page: '',
  band: 'border-y border-border bg-band',
  inverse: 'band-inverse',
  hero: 'hero-ground border-t border-border',
} as const;

export function Section({
  id,
  tone = 'page',
  reveal = false,
  className,
  children,
  ...rest
}: SectionProps) {
  return (
    <section id={id} className={cn(GROUND[tone], id && 'scroll-mt-16')} {...rest}>
      <div
        data-reveal={reveal ? '' : undefined}
        className={cn('mx-auto w-full max-w-page px-6 py-20 lg:py-24', className)}
      >
        {children}
      </div>
    </section>
  );
}

/**
 * The heading beside a long body. On a wide screen it stays in view while the
 * body scrolls past it, so a reader deep in a table still sees its question.
 */
export function SectionSplit({ head, children }: { head: ReactNode; children: ReactNode }) {
  return (
    <div className="grid grid-cols-1 gap-10 lg:grid-cols-[360px_minmax(0,1fr)] lg:gap-14">
      <div className="flex flex-col gap-3 lg:sticky lg:top-24 lg:self-start">{head}</div>
      {children}
    </div>
  );
}
