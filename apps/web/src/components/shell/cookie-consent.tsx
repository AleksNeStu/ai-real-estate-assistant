'use client';

import { useEffect, useId, useState } from 'react';
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import {
  OPEN_CONSENT_EVENT,
  getConsent,
  globalPrivacyControl,
  setConsent,
} from '@/lib/consent';

/**
 * The cookie banner.
 *
 * Shown until the visitor answers, and again from the footer's "Cookie
 * settings". Accept and reject are the same button, side by side - a refusal
 * is never smaller, greyer or one click further away than a yes (EDPB
 * guidelines 03/2022 on deceptive design). The banner never takes the teal
 * action of the screen: it is a question, not the thing the page is for.
 *
 * A browser that sends Global Privacy Control is answered "no" without
 * asking; the visitor can still opt in from the settings.
 */
export function CookieConsent() {
  const t = useTranslations('consent');
  const locale = useLocale();
  const titleId = useId();
  const [open, setOpen] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const [analytics, setAnalytics] = useState(false);

  useEffect(() => {
    const existing = getConsent();
    if (!existing) {
      if (globalPrivacyControl()) {
        setConsent(false);
      } else {
        setOpen(true);
      }
    } else {
      setAnalytics(existing.analytics);
    }

    const reopen = () => {
      setAnalytics(getConsent()?.analytics ?? false);
      setChoosing(true);
      setOpen(true);
    };
    window.addEventListener(OPEN_CONSENT_EVENT, reopen);
    return () => window.removeEventListener(OPEN_CONSENT_EVENT, reopen);
  }, []);

  if (!open) return null;

  const answer = (value: boolean) => {
    setConsent(value);
    setAnalytics(value);
    setOpen(false);
    setChoosing(false);
  };

  return (
    <section
      role="dialog"
      aria-modal="false"
      aria-labelledby={titleId}
      data-testid="cookie-consent"
      className={`fixed inset-x-2 bottom-2 z-50 rounded-lg border border-border bg-background p-3 text-foreground shadow-lg sm:bottom-4 sm:left-4 sm:right-auto sm:max-w-md sm:p-4 ${
        // On a wide screen the card covered the first screen's content;
        // there it is a slim bar along the bottom edge instead.
        choosing ? '' : 'lg:right-4 lg:flex lg:max-w-none lg:items-center lg:gap-6 lg:py-3'
      }`}
    >
      <h2 id={titleId} className="text-app font-semibold lg:shrink-0">
        {t('title')}
      </h2>
      <p className={`mt-1 text-annot text-muted-foreground sm:mt-1.5 sm:text-label ${choosing ? '' : 'lg:mt-0 lg:flex-1'}`}>
        {t('body')}{' '}
        <Link
          href={`/${locale}/privacy#cookies`}
          className="underline underline-offset-4 hover:text-foreground"
        >
          {t('more')}
        </Link>
      </p>

      {choosing && (
        <div className="mt-3 border-t border-border">
          <div className="flex items-start justify-between gap-4 border-b border-border py-3">
            <span className="flex flex-col gap-0.5">
              <span className="text-label font-medium">{t('necessary.title')}</span>
              <span className="text-annot text-muted-foreground">{t('necessary.body')}</span>
            </span>
            <Switch id={`${titleId}-necessary`} checked disabled aria-label={t('necessary.title')} />
          </div>
          <div className="flex items-start justify-between gap-4 border-b border-border py-3">
            <span className="flex flex-col gap-0.5">
              <span className="text-label font-medium">{t('analytics.title')}</span>
              <span className="text-annot text-muted-foreground">{t('analytics.body')}</span>
            </span>
            <Switch
              id={`${titleId}-analytics`}
              checked={analytics}
              onCheckedChange={setAnalytics}
              aria-label={t('analytics.title')}
            />
          </div>
        </div>
      )}

      <div className={`mt-2.5 sm:mt-3 ${choosing ? 'flex' : 'grid grid-cols-3 lg:mt-0 lg:shrink-0'} items-center gap-2 sm:flex sm:flex-wrap`}>
        {choosing ? (
          <Button size="sm" variant="outline" onClick={() => answer(analytics)}>
            {t('save')}
          </Button>
        ) : (
          <>
            <Button size="sm" variant="outline" onClick={() => answer(false)}>
              {t('reject')}
            </Button>
            <Button size="sm" variant="outline" onClick={() => answer(true)}>
              {t('accept')}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setChoosing(true)}>
              {t('choose')}
            </Button>
          </>
        )}
      </div>
    </section>
  );
}

/** The footer link that reopens the banner. */
export function CookieSettingsLink({ className }: { className?: string }) {
  const t = useTranslations('consent');
  return (
    <button
      type="button"
      onClick={() => window.dispatchEvent(new Event(OPEN_CONSENT_EVENT))}
      className={className}
    >
      {t('settings')}
    </button>
  );
}
