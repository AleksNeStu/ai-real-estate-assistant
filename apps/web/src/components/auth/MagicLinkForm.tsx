'use client';

import { useEffect, useState } from 'react';
import { Loader2, Mail } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { AuthField, AuthStatus } from '@/components/auth/auth-shell';
import { getCapabilities } from '@/lib/api';
import { requestMagicLink } from '@/lib/auth';

/**
 * Sign in by an e-mailed link - the passwordless path.
 *
 * Rendered only when the deployment says it can deliver the link
 * (`auth.magic_link`), and folded behind one quiet control so the screen
 * keeps a single primary action. The answer is the same for every address,
 * so the form says "check your inbox" whether or not an account exists.
 */
export function MagicLinkForm() {
  const t = useTranslations('auth.magicLink');
  const [available, setAvailable] = useState(false);
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle');

  useEffect(() => {
    let cancelled = false;
    getCapabilities()
      .then((c) => {
        if (!cancelled) setAvailable(c.auth.magic_link === true);
      })
      .catch(() => {
        if (!cancelled) setAvailable(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (!available) return null;

  if (!open) {
    return (
      <Button
        type="button"
        variant="ghost"
        className="w-full gap-2 text-muted-foreground"
        onClick={() => setOpen(true)}
      >
        <Mail className="h-4 w-4" aria-hidden="true" />
        {t('open')}
      </Button>
    );
  }

  if (state === 'sent') {
    return <AuthStatus tone="success">{t('sent')}</AuthStatus>;
  }

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const email = String(new FormData(event.currentTarget).get('magic-email') || '').trim();
    if (!email) return;
    setState('sending');
    try {
      await requestMagicLink(email);
      setState('sent');
    } catch {
      setState('error');
    }
  }

  return (
    <form method="post" onSubmit={onSubmit} className="flex flex-col gap-3" aria-label={t('open')}>
      <AuthField label={t('emailLabel')} htmlFor="magic-email">
        <Input
          id="magic-email"
          name="magic-email"
          type="email"
          autoComplete="email"
          required
          disabled={state === 'sending'}
        />
      </AuthField>
      {state === 'error' && <AuthStatus tone="destructive">{t('failed')}</AuthStatus>}
      <Button type="submit" variant="outline" className="w-full" disabled={state === 'sending'}>
        {state === 'sending' && <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />}
        {t('submit')}
      </Button>
    </form>
  );
}
