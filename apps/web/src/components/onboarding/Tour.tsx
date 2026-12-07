'use client';

import { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  ChevronRight,
  Sparkles,
  Search,
  MessageSquare,
  TrendingUp,
  Languages,
  type LucideIcon,
} from 'lucide-react';
import { useTranslations } from 'next-intl';
import { usePathname } from '@/i18n/navigation';
import { getConsent, onConsentChange } from '@/lib/consent';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';

const STORAGE_KEY = 'onboarding-tour-dismissed-v1';

type StepId = 'welcome' | 'search' | 'chat' | 'valuation' | 'languages';

interface TourStepConfig {
  id: StepId;
  icon: LucideIcon;
}

const STEP_CONFIG: TourStepConfig[] = [
  { id: 'welcome', icon: Sparkles },
  { id: 'search', icon: Search },
  { id: 'chat', icon: MessageSquare },
  { id: 'valuation', icon: TrendingUp },
  { id: 'languages', icon: Languages },
];

interface TourStep extends TourStepConfig {
  title: string;
  body: string;
}

/**
 * Onboarding tour shown to first-time visitors.
 *
 * Behavior:
 *  - Never shown on the landing (the marketing route); only inside the app.
 *  - Hidden until 1.5 s after mount (lets the page render first).
 *  - 5 steps with a step indicator, Next / Skip / Done actions.
 *  - Dismissed state persisted in localStorage under `onboarding-tour-dismissed-v1`.
 *  - Server-render safe (guards `typeof window`).
 *  - Respects the user's `prefers-reduced-motion` via framer-motion defaults.
 *  - Strings come from next-intl `tour.*` namespace; Polish translations
 *    shipped in commit [TBD]. Other locales fall back to English until
 *    F-20260925-5 follow-up fills in `messages/{en,ru,de,es,it,pt,tr,uk}.json`.
 */
export function OnboardingTour() {
  const t = useTranslations('tour');
  const steps: TourStep[] = STEP_CONFIG.map((c) => ({
    ...c,
    title: t(`${c.id}.title`),
    body: t(`${c.id}.body`),
  }));
  const [step, setStep] = useState(0);
  const [show, setShow] = useState(false);
  // The landing is the page that asks the visitor one question: the search
  // box. A tour that walks through the app belongs inside the app, so on the
  // marketing route it never starts (and never takes the bottom of the
  // screen from the cookie notice).
  const onLanding = (usePathname() || '/') === '/';

  useEffect(() => {
    if (typeof window === 'undefined' || onLanding) return;
    try {
      const dismissed = window.localStorage.getItem(STORAGE_KEY);
      if (dismissed) return;
    } catch {
      // localStorage may be unavailable (private mode, quota). Show the tour.
    }
    // One question at a time: the tour waits until the cookie banner has
    // been answered, so the two never stand on the screen together.
    let timer: number | undefined;
    const start = () => {
      timer = window.setTimeout(() => setShow(true), 1500);
    };
    if (getConsent()) {
      start();
      return () => window.clearTimeout(timer);
    }
    const stop = onConsentChange(() => {
      stop();
      start();
    });
    return () => {
      stop();
      window.clearTimeout(timer);
    };
  }, [onLanding]);

  const persistDismiss = useCallback(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(STORAGE_KEY, '1');
    } catch {
      // ignore
    }
  }, []);

  const dismiss = useCallback(() => {
    setShow(false);
    persistDismiss();
  }, [persistDismiss]);

  const next = useCallback(() => {
    if (step >= STEP_CONFIG.length - 1) {
      dismiss();
    } else {
      setStep((s) => s + 1);
    }
  }, [step, dismiss]);

  if (!show || onLanding) return null;

  const current = steps[step];
  const Icon = current.icon;
  const isLast = step === steps.length - 1;

  return (
    <AnimatePresence>
      <motion.div
        key="onboarding-tour"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: 20 }}
        transition={{ duration: 0.25 }}
        className="fixed inset-x-4 bottom-4 z-40 shadow-xl sm:left-auto sm:w-80"
        role="dialog"
        aria-live="polite"
        aria-label={t('ariaLabel')}
      >
        <Card className="p-4">
          <div className="flex items-start gap-3 mb-3">
            <div className="flex-shrink-0">
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-primary/10">
                <Icon className="h-4 w-4 text-primary" aria-hidden="true" />
              </div>
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-app font-semibold text-foreground">{current.title}</p>
              <p className="text-annot text-muted-foreground mt-1 leading-relaxed">
                {current.body}
              </p>
            </div>
            <button
              type="button"
              onClick={dismiss}
              className="flex size-11 flex-shrink-0 items-center justify-center text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
              aria-label={t('closeAria')}
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="flex items-center justify-between gap-2">
            <div className="flex gap-1" aria-hidden="true">
              {steps.map((_, i) => (
                <span
                  key={i}
                  className={`h-1.5 rounded-full transition-all ${
                    i === step ? 'w-6 bg-primary' : 'w-1.5 bg-muted/40'
                  }`}
                />
              ))}
            </div>
            <div className="flex items-center gap-2">
              <Button variant="ghost" size="sm" onClick={dismiss}>
                {t('skip')}
              </Button>
              <Button size="sm" onClick={next}>
                {isLast ? t('done') : t('next')}
                {!isLast && <ChevronRight className="h-3 w-3 ml-1" aria-hidden="true" />}
              </Button>
            </div>
          </div>
        </Card>
      </motion.div>
    </AnimatePresence>
  );
}
