'use client';

import { useTranslations } from 'next-intl';

/**
 * The skip link. It keeps one size in every state: it waits above the window
 * and slides into view on focus, instead of growing out of `sr-only` - a
 * state that changes the size of a control moves what is around it.
 */
export function SkipNav() {
  const t = useTranslations('common');

  return (
    <a
      href="#main-content"
      className="fixed top-4 left-4 z-50 -translate-y-24 rounded-md bg-primary px-4 py-2 text-primary-foreground transition-transform focus:translate-y-0 focus:outline-2 focus:outline-ring"
    >
      {t('skipToContent')}
    </a>
  );
}
