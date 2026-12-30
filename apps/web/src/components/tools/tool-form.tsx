'use client';

import type { ReactNode } from 'react';

import { Input, type InputProps } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { cn } from '@/lib/utils';

/**
 * The shell every tool shares: the form on the left - its title, its fields,
 * its one primary action, its failure - and the output on the right.
 */
export function ToolForm({
  title,
  description,
  children,
  actions,
  error,
  hint,
  output,
  onSubmit,
}: {
  title: string;
  description?: ReactNode;
  children: ReactNode;
  actions: ReactNode;
  error?: string | null;
  hint?: string | null;
  output?: ReactNode;
  /** Submitting the form (Enter in a field) runs the tool. */
  onSubmit?: () => void;
}) {
  return (
    <section className="grid grid-cols-1 gap-6 lg:grid-cols-[360px_minmax(0,1fr)]">
      <form
        method="post"
        className="flex flex-col gap-3"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit?.();
        }}
      >
        <h2 className="text-h3 font-medium">{title}</h2>
        {description ? <p className="m-0 text-app text-muted-foreground">{description}</p> : null}
        {children}
        <div className="flex flex-wrap items-center gap-2">{actions}</div>
        {error ? (
          <p className="m-0 text-app text-destructive" role="alert">
            {error}
          </p>
        ) : null}
        {hint ? <p className="m-0 text-app text-muted-foreground">{hint}</p> : null}
      </form>
      <div className="flex min-w-0 flex-col gap-3">{output}</div>
    </section>
  );
}

/** A labelled field: the label names it, the placeholder only shows an example. */
export function ToolField({
  id,
  label,
  className,
  ...input
}: { id: string; label: string; className?: string } & InputProps) {
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <Label htmlFor={id} className="text-label text-muted-foreground">
        {label}
      </Label>
      <Input id={id} {...input} />
    </div>
  );
}

/** A number typed into a field, or null when it is empty or not a number. */
export function parseNumber(value: string): number | null {
  const normalised = value.trim().replace(/\s/g, '').replace(',', '.');
  if (normalised === '') return null;
  const number = Number(normalised);
  return Number.isFinite(number) ? number : null;
}
