'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import { AlertCircle, CheckCircle2, Loader2, Mail } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { BuildMetadata } from '@/components/layout/build-metadata';
import { getOrCreateVisitorId } from '@/lib/visitor-tracking';
import { isValidEmail } from '@/lib/email';
import { getCapabilities } from '@/lib/api';
import { OutboundLink } from '@/components/shell/outbound-link';
import { LANDING_SLOTS, withUtm } from '@/lib/utm';
import { CookieSettingsLink } from '@/components/shell/cookie-consent';
import { ReplayTourLink } from '@/components/onboarding/replay-tour';

type SubmitState = 'idle' | 'loading' | 'success' | 'error';

/**
 * Site-wide lead capture surface.
 *
 * Posts the visitor's email to the public `POST /api/v1/leads/visitor`
 * endpoint, which creates (or updates) the visitor lead and feeds the lead
 * scoring pipeline. Tracking must never break the page, so every failure is
 * reported in the UI instead of thrown.
 *
 * The copy does not promise a subscription the deployment cannot keep: when
 * the mail service is a dummy, the footer says so instead of claiming that
 * listings will arrive by e-mail.
 */
export function SiteFooter() {
  const t = useTranslations('footer');
  const tLegal = useTranslations('consent.footer');
  const locale = useLocale();
  const [email, setEmail] = useState('');
  const [state, setState] = useState<SubmitState>('idle');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [emailEnabled, setEmailEnabled] = useState(true);

  useEffect(() => {
    let cancelled = false;

    getCapabilities()
      .then((capabilities) => {
        if (!cancelled) setEmailEnabled(capabilities.email.enabled);
      })
      .catch(() => {
        // The capability endpoint is unreachable: keep the optimistic copy
        // rather than claiming on the visitor's behalf that e-mail is off.
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const trimmedEmail = email.trim();
    if (!isValidEmail(trimmedEmail)) {
      setState('error');
      setErrorMessage(t('errorInvalidEmail'));
      return;
    }

    setState('loading');
    setErrorMessage(null);

    try {
      const response = await fetch('/api/v1/leads/visitor', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          visitor_id: getOrCreateVisitorId(),
          email: trimmedEmail,
          source: 'organic',
          // A contact request, not a marketing consent: the address is stored
          // and one e-mail is sent when the tier launches. Recording a consent
          // timestamp the visitor never gave would say something nobody said.
          consent_given: false,
        }),
      });

      if (!response.ok) {
        throw new Error(`lead capture failed with status ${response.status}`);
      }

      setState('success');
      setEmail('');
    } catch {
      setState('error');
      setErrorMessage(t('errorGeneric'));
    }
  };

  return (
    <footer className="border-t bg-band" aria-labelledby="site-footer-heading">
      <div className="mx-auto w-full max-w-page px-6 py-8">
        <div className="mx-auto max-w-xl text-center">
          <h2 id="site-footer-heading" className="text-h3 font-semibold">
            {t('title')}
          </h2>
          <p className="mt-2 text-app text-muted-foreground">{t('description')}</p>

          {state === 'success' ? (
            <p
              className="mt-6 flex items-center justify-center gap-2 text-app font-medium text-success"
              role="status"
            >
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              {t('success')}
            </p>
          ) : (
            <form method="post" onSubmit={handleSubmit} className="mt-6" noValidate>
              <div className="flex flex-col gap-2 sm:flex-row sm:items-start">
                <div className="flex-1 text-left">
                  <label htmlFor="site-footer-email" className="sr-only">
                    {t('emailLabel')}
                  </label>
                  <div className="relative">
                    <Mail
                      className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <Input
                      id="site-footer-email"
                      name="email"
                      type="email"
                      autoComplete="email"
                      required
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                      placeholder={t('emailPlaceholder')}
                      aria-label={t('emailLabel')}
                      aria-invalid={state === 'error' ? 'true' : undefined}
                      className="pl-9"
                      disabled={state === 'loading'}
                    />
                  </div>
                </div>
                {/* Ink, not teal: the one teal action of a screen is the page's own. */}
                <Button type="submit" variant="ink" disabled={state === 'loading'} className="sm:mt-0">
                  {state === 'loading' ? (
                    <>
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
                      {t('submitting')}
                    </>
                  ) : (
                    t('submit')
                  )}
                </Button>
              </div>

              {state === 'error' && errorMessage && (
                <p
                  className="mt-3 flex items-center justify-center gap-2 text-app text-destructive"
                  role="alert"
                >
                  <AlertCircle className="h-4 w-4" aria-hidden="true" />
                  {errorMessage}
                </p>
              )}

              <p className="mt-3 text-annot text-muted-foreground">{t('consent')}</p>

              {!emailEnabled && (
                <p className="mt-2 text-annot text-muted-foreground" role="note">
                  {t('demoNotice')}
                </p>
              )}
            </form>
          )}

          <p className="mx-auto mt-6 max-w-measure text-annot text-muted-foreground">
            {t('studioNote')}{' '}
            <OutboundLink
              outboundTarget="nestlab.tech"
              campaign="studio"
              slot={LANDING_SLOTS.footer}
              href={withUtm('https://nestlab.tech', {
                medium: 'app',
                campaign: 'studio',
                content: LANDING_SLOTS.footer,
              })}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-foreground underline underline-offset-4 hover:no-underline"
            >
              {t('studioLink')}
            </OutboundLink>
          </p>

          <nav
            aria-label={tLegal('legal')}
            className="mt-3 flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-annot text-muted-foreground"
          >
            <Link href={`/${locale}/privacy`} className="hover:text-foreground">
              {tLegal('privacy')}
            </Link>
            <Link href={`/${locale}/terms`} className="hover:text-foreground">
              {tLegal('terms')}
            </Link>
            <CookieSettingsLink className="hover:text-foreground" />
            <ReplayTourLink className="hover:text-foreground" />
          </nav>

          <div className="mt-3 flex justify-center">
            <BuildMetadata />
          </div>
        </div>
      </div>
    </footer>
  );
}
