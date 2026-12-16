'use client';

import { useTranslations } from 'next-intl';

/** The event that brings a dismissed tour back. */
export const REPLAY_TOUR_EVENT = 'onboarding-tour:replay';

/**
 * The footer link that brings the tour back. A dismissal with no way back
 * is a lost explanation, so the footer keeps one next to the cookie choice.
 */
export function ReplayTourLink({ className }: { className?: string }) {
  const t = useTranslations('tour');
  return (
    <button
      type="button"
      onClick={() => window.dispatchEvent(new Event(REPLAY_TOUR_EVENT))}
      className={className}
    >
      {t('replay')}
    </button>
  );
}
