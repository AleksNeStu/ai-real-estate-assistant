'use client';

import { Suspense, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { Loader2 } from 'lucide-react';

import { AuthCard, AuthHeading, AuthLinks, AuthNote, AuthStatus } from '@/components/auth/auth-shell';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api';
import { signInWithLink } from '@/lib/auth';

/** The server's own codes; each has a sentence. Anything else is "try again". */
const REFUSED = ['link_invalid', 'account_inactive'];

/**
 * Where the link of the sign-in letter leads.
 *
 * Opening the page does nothing: mail scanners open every link of a letter
 * before the person does, and the link works once. The click signs in.
 */
function MagicLinkContent() {
  const t = useTranslations('auth');
  const locale = useLocale();
  const token = useSearchParams().get('token') ?? '';
  const [state, setState] = useState<'ready' | 'signing' | 'refused' | 'failed'>(
    token ? 'ready' : 'refused'
  );
  const [reason, setReason] = useState('link_invalid');

  async function signIn() {
    setState('signing');
    try {
      await signInWithLink(token);
      // A full load: the page that finishes a sign-in reads the new session.
      window.location.assign(`/${locale}/auth/oauth/callback`);
    } catch (error) {
      if (error instanceof ApiError && REFUSED.includes(error.message)) {
        setReason(error.message);
        setState('refused');
      } else {
        setState('failed');
      }
    }
  }

  if (state === 'refused') {
    return (
      <AuthCard>
        <AuthHeading title={t('magicLink.confirmTitle')} />
        <AuthStatus tone="destructive">{t(`oauth.errors.${reason}`)}</AuthStatus>
        <AuthLinks>
          <Link
            href={`/${locale}/auth/login`}
            className="font-medium text-foreground underline underline-offset-4 hover:text-primary"
          >
            {t('magicLink.askAgain')}
          </Link>
        </AuthLinks>
        <AuthNote>{t('note')}</AuthNote>
      </AuthCard>
    );
  }

  return (
    <AuthCard>
      <AuthHeading title={t('magicLink.confirmTitle')} description={t('magicLink.confirmText')} />
      {state === 'failed' && (
        <AuthStatus tone="destructive">{t('magicLink.confirmFailed')}</AuthStatus>
      )}
      <Button size="lg" className="w-full px-4" onClick={signIn} disabled={state === 'signing'}>
        {state === 'signing' && (
          <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
        )}
        {t('login.submit')}
      </Button>
      <AuthNote>{t('note')}</AuthNote>
    </AuthCard>
  );
}

export default function MagicLinkPage() {
  return (
    <Suspense fallback={<AuthCard>{null}</AuthCard>}>
      <MagicLinkContent />
    </Suspense>
  );
}
