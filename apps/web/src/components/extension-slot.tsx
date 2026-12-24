'use client';

import type { ComponentProps, ComponentType } from 'react';

import { ErrorBoundary } from '@/components/ErrorBoundary';
import { slots } from '@/extensions/slots';
import type { Slots } from '@/lib/extensions';

type BlockProps<Name extends keyof Slots> = ComponentProps<NonNullable<Slots[Name]>>;

/**
 * The block a distribution puts in this place, or nothing.
 *
 * A block that fails while it renders disappears: the page is worth more than
 * what was added to it.
 */
export function ExtensionSlot<Name extends keyof Slots>({
  name,
  ...props
}: { name: Name } & BlockProps<Name>) {
  const Block = slots[name] as ComponentType<typeof props> | undefined;
  if (!Block) return null;
  return (
    <ErrorBoundary fallback={<></>}>
      <Block {...props} />
    </ErrorBoundary>
  );
}
