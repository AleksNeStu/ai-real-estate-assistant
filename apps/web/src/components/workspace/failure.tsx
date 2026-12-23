'use client';

import { useTranslations } from 'next-intl';

import { userErrorMessage } from '@/lib/api';

/** Turns what a request failed with into a sentence for the person at the screen. */
export function useFailure(): (error: unknown) => string {
  const t = useTranslations('error');
  return (error) => userErrorMessage(error, t);
}

export function FailureNote({ children }: { children: string | null }) {
  if (!children) return null;
  return (
    <p className="m-0 text-app text-destructive" role="alert">
      {children}
    </p>
  );
}
