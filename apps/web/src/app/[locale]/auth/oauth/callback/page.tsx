'use client';

import { Suspense, useEffect, useMemo } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { AuthCard, AuthHeading, AuthNote, AuthStatus } from '@/components/auth/auth-shell';

/** The error codes the backend's callback sends back (api/routers/auth_jwt.py). */
const KNOWN_ERRORS = [
  'account_exists',
  'access_denied',
  'invalid_state',
  'provider_unavailable',
  'account_inactive',
  'link_invalid',
] as const;

function OAuthCallbackContent() {
  const t = useTranslations('auth');
  const router = useRouter();
  const searchParams = useSearchParams();

  // Derive state from URL params directly (no setState in effect)
  const error = searchParams.get('error');

  const { status, message } = useMemo(() => {
    if (error) {
      // Only the backend's own codes become a sentence. The free text a
      // provider (or anyone crafting the link) puts into the URL is never
      // shown on this page.
      const code = (KNOWN_ERRORS as readonly string[]).includes(error) ? error : 'generic';
      return {
        status: 'error' as const,
        message: t(`oauth.errors.${code}`),
      };
    }
    return {
      status: 'success' as const,
      message: t('oauth.success'),
    };
  }, [error, t]);

  // Handle redirects in effect (side effects, not state updates)
  useEffect(() => {
    const redirectTimer = setTimeout(
      () => {
        router.push(error ? '/auth/login' : '/');
      },
      error ? 5000 : 1000
    );

    return () => clearTimeout(redirectTimer);
  }, [error, router]);

  return (
    <AuthCard>
      <AuthHeading title={t('oauth.signingIn')} description={t('oauth.pleaseWait')} />
      <AuthStatus tone={status === 'success' ? 'success' : 'destructive'}>{message}</AuthStatus>
      {status === 'error' && (
        <p className="text-app text-muted-foreground">{t('oauth.redirecting')}</p>
      )}
      <AuthNote>{t('note')}</AuthNote>
    </AuthCard>
  );
}

/**
 * OAuth Callback Page
 *
 * This page handles the OAuth callback from every provider (Google, Microsoft, GitHub, LinkedIn).
 * The backend OAuth endpoint sets the auth cookies directly, so this page
 * just needs to wait for the redirect and then forward to the dashboard.
 */
export default function OAuthCallbackPage() {
  const t = useTranslations('auth');
  return (
    <Suspense
      fallback={
        <AuthCard>
          <AuthHeading title={t('oauth.signingIn')} description={t('oauth.pleaseWait')} />
          <div className="flex items-center gap-2.5 py-4 text-app text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            <span>{t('oauth.pleaseWait')}</span>
          </div>
        </AuthCard>
      }
    >
      <OAuthCallbackContent />
    </Suspense>
  );
}
