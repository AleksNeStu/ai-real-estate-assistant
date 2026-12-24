'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { buildHeaders, getApiUrl } from '@/lib/api/client';
import { getCapabilities } from '@/lib/api/capabilities';
import { isValidEmail } from '@/lib/email';
import { getOrCreateVisitorId } from '@/lib/visitor-tracking';
import { reportOutbound } from '@/lib/attribution';
import { LANDING_SLOTS } from '@/lib/utm';
import { CheckCircle2 } from 'lucide-react';
import { Button } from '@/components/ui/button';

/**
 * The PropVector AI waitlist.
 *
 * The address goes into the same lead pipeline the footer's form uses, with
 * its own source, so the studio can tell a waitlist signup from an ordinary
 * contact. The promise depends on what the deployment can actually do: if
 * there is no mail sender, the form says the address is noted and stops
 * there - it never promises an e-mail that will not arrive.
 */

type SubmitState = 'idle' | 'loading' | 'success' | 'error';

export function WaitlistForm() {
  const t = useTranslations('landing');
  const [email, setEmail] = useState('');
  const [state, setState] = useState<SubmitState>('idle');
  const [canMail, setCanMail] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        // The shared answer: the footer asks the same question on the same
        // page, and two copies of one request is one request too many.
        const capabilities = await getCapabilities();
        if (!cancelled) setCanMail(Boolean(capabilities.lead_capture?.waitlist_enabled));
      } catch {
        // Without the capabilities we make no promise about an e-mail.
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = email.trim();
    // The form posts a contact request, not a marketing consent: the address
    // is stored and one e-mail is sent when the tier launches. Storing a
    // consent timestamp the visitor never gave would be a record that says
    // something nobody said, so the flag is false and the promise in the
    // copy is the one the deployment keeps.
    if (!isValidEmail(trimmed)) {
      setState('error');
      return;
    }

    setState('loading');
    try {
      const response = await fetch(`${getApiUrl()}/leads/visitor`, {
        method: 'POST',
        headers: buildHeaders(),
        body: JSON.stringify({
          visitor_id: getOrCreateVisitorId(),
          email: trimmed,
          source: 'propvector_waitlist',
          consent_given: false,
        }),
      });
      if (!response.ok) throw new Error(`waitlist failed: ${response.status}`);
      setState('success');
      setEmail('');
      void reportOutbound('propvector', LANDING_SLOTS.waitlist, 'propvector');
    } catch {
      setState('error');
    }
  }

  if (state === 'success') {
    return (
      <p role="status" className="m-0 flex items-start gap-2 text-app text-success">
        <CheckCircle2 className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        {/* The promise has to match what the deployment can keep. The
            success line used to answer with "One e-mail at launch" even when
            no mail sender is configured - a promise the deployment cannot
            keep, printed at the moment the visitor is most likely to believe
            it. */}
        <span>
          {canMail ? t('exits.hosted.waitlistSuccess') : t('exits.hosted.waitlistNoteNoMail')}
        </span>
      </p>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-1.5" noValidate>
      {/* The note sits ABOVE the field, so the last row of the card is the
          control itself - the three cards of the strip then end on the same
          line, the way the other two end on their link. */}
      <span
        id="waitlist-hint"
        className={`text-annot ${state === 'error' ? 'text-destructive' : 'text-muted-foreground'}`}
        role={state === 'error' ? 'alert' : undefined}
      >
        {state === 'error'
          ? t('exits.hosted.waitlistInvalid')
          : canMail
            ? t('exits.hosted.waitlistHint')
            : t('exits.hosted.waitlistHintNoMail')}
      </span>
      <div className="flex flex-col gap-1.5 sm:flex-row">
        <label htmlFor="waitlist-email" className="sr-only">
          {t('exits.hosted.waitlistLabel')}
        </label>
        <input
          id="waitlist-email"
          name="email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder={t('exits.hosted.waitlistPlaceholder')}
          aria-label={t('exits.hosted.waitlistLabel')}
          aria-invalid={state === 'error' ? 'true' : undefined}
          aria-describedby="waitlist-hint"
          className={`h-10 min-w-0 shrink-0 rounded-md sm:flex-1 border bg-background px-3 text-app text-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:outline-ring ${
            state === 'error' ? 'border-destructive' : 'border-border'
          }`}
        />
        <Button type="submit" variant="ink" disabled={state === 'loading'}>
          {t('exits.hosted.waitlistSubmit')}
        </Button>
      </div>
    </form>
  );
}
