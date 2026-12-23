'use client';

import { useEffect, useState, type ReactNode } from 'react';
import { Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { AuthDivider } from '@/components/auth/auth-shell';
import { oauthLogin, type OAuthProviderName } from '@/lib/auth';
import { getCapabilities } from '@/lib/api';
import { keepReturnPath } from '@/lib/return-path';

interface OAuthButtonsProps {
  isLoading?: boolean;
  className?: string;
}

/**
 * The provider marks. Brand colours are a brand, not a theme, so this file is
 * the one place the design-token lint allows hex literals. `lucide-react`
 * ships no brand marks; these are drawn from the providers' own guidelines.
 */
function GoogleMark() {
  return (
    <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true" data-testid="google-icon">
      <path
        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
        fill="#4285F4"
      />
      <path
        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
        fill="#34A853"
      />
      <path
        d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
        fill="#FBBC05"
      />
      <path
        d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
        fill="#EA4335"
      />
    </svg>
  );
}

function MicrosoftMark() {
  return (
    <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true" data-testid="microsoft-icon">
      <rect x="1" y="1" width="10.5" height="10.5" fill="#F25022" />
      <rect x="12.5" y="1" width="10.5" height="10.5" fill="#7FBA00" />
      <rect x="1" y="12.5" width="10.5" height="10.5" fill="#00A4EF" />
      <rect x="12.5" y="12.5" width="10.5" height="10.5" fill="#FFB900" />
    </svg>
  );
}

function GitHubMark() {
  return (
    <svg
      className="h-4 w-4"
      viewBox="0 0 24 24"
      aria-hidden="true"
      fill="currentColor"
      data-testid="github-icon"
    >
      <path d="M12 .3a12 12 0 0 0-3.8 23.38c.6.12.83-.26.83-.57L9 21.07c-3.34.72-4.04-1.61-4.04-1.61-.55-1.39-1.34-1.76-1.34-1.76-1.08-.74.09-.73.09-.73 1.2.09 1.83 1.24 1.83 1.24 1.07 1.83 2.81 1.3 3.5 1 .1-.78.42-1.31.76-1.61-2.67-.3-5.47-1.33-5.47-5.93 0-1.31.47-2.38 1.24-3.22-.14-.3-.54-1.52.1-3.18 0 0 1-.32 3.3 1.23a11.5 11.5 0 0 1 6 0c2.28-1.55 3.29-1.23 3.29-1.23.64 1.66.24 2.88.12 3.18a4.65 4.65 0 0 1 1.23 3.22c0 4.61-2.8 5.63-5.48 5.92.42.36.81 1.1.81 2.22l-.01 3.29c0 .31.2.69.82.57A12 12 0 0 0 12 .3" />
    </svg>
  );
}

function LinkedInMark() {
  return (
    <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true" data-testid="linkedin-icon">
      <path
        d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z"
        fill="#0A66C2"
      />
    </svg>
  );
}

function AppleMark() {
  return (
    <svg
      className="h-4 w-4"
      viewBox="0 0 24 24"
      aria-hidden="true"
      fill="currentColor"
      data-testid="apple-icon"
    >
      <path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.81-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M13 3.5c.73-.83 1.94-1.46 2.94-1.5.13 1.17-.34 2.35-1.04 3.19-.69.85-1.83 1.51-2.95 1.42-.15-1.15.41-2.35 1.05-3.11z" />
    </svg>
  );
}

/**
 * Every provider the interface knows, in the order the buttons appear:
 * Google first (the broadest audience), then the work account, then the
 * developer one, then the professional network.
 */
export const PROVIDERS: { id: OAuthProviderName; label: string; mark: () => ReactNode }[] = [
  { id: 'google', label: 'Google', mark: GoogleMark },
  { id: 'microsoft', label: 'Microsoft', mark: MicrosoftMark },
  { id: 'github', label: 'GitHub', mark: GitHubMark },
  { id: 'linkedin', label: 'LinkedIn', mark: LinkedInMark },
  { id: 'apple', label: 'Apple', mark: AppleMark },
];

/**
 * The sign-in buttons of the configured providers, and the divider under them.
 *
 * The buttons used to be rendered unconditionally: a visitor on a deployment
 * without OAuth clicked Google, got a 403 and a toast carrying the raw API
 * string "Google OAuth is not enabled". The backend knows which providers are
 * configured, so the buttons are rendered only for those, and a failed call
 * reports a sentence instead of the API detail.
 *
 * The divider is part of this component on purpose. The divider says "or with
 * e-mail", so it may only appear when there is something above it - when no
 * provider is configured the component renders nothing at all, divider
 * included, and the e-mail form stands on its own.
 */
export function OAuthButtons({ isLoading = false, className }: OAuthButtonsProps) {
  const [isRedirecting, setIsRedirecting] = useState<OAuthProviderName | null>(null);
  const [enabledProviders, setEnabledProviders] = useState<OAuthProviderName[]>([]);
  const t = useTranslations('auth');

  useEffect(() => {
    let cancelled = false;

    getCapabilities()
      .then((capabilities) => {
        if (cancelled) return;
        const oauth = capabilities.auth.oauth as Partial<Record<OAuthProviderName, boolean>>;
        setEnabledProviders(PROVIDERS.filter((p) => oauth[p.id] === true).map((p) => p.id));
      })
      .catch(() => {
        // The capability endpoint is unreachable. Assume that no provider is
        // configured rather than offering a button that cannot work.
        if (!cancelled) setEnabledProviders([]);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const handleOAuthLogin = async (provider: OAuthProviderName) => {
    setIsRedirecting(provider);
    keepReturnPath(new URLSearchParams(window.location.search).get('redirect'));
    try {
      await oauthLogin(provider);
    } catch {
      // The backend detail ("Google OAuth is not enabled") is not something a
      // visitor can act on — report it in the words of the interface.
      toast.error(t('oauth.failed'));
      setIsRedirecting(null);
    }
  };

  if (enabledProviders.length === 0) {
    return null;
  }

  return (
    <div className={className}>
      <div className="flex flex-col gap-2">
        {PROVIDERS.filter((p) => enabledProviders.includes(p.id)).map((provider) => (
          <Button
            key={provider.id}
            type="button"
            variant="outline"
            className="w-full gap-2"
            aria-label={t('oauth.continueWith', { provider: provider.label })}
            onClick={() => handleOAuthLogin(provider.id)}
            disabled={isLoading || isRedirecting !== null}
            aria-busy={isRedirecting === provider.id}
          >
            {isRedirecting === provider.id ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              provider.mark()
            )}
            {provider.label}
          </Button>
        ))}
      </div>
      <div className="mt-4">
        <AuthDivider label={t('login.orWithEmail')} />
      </div>
    </div>
  );
}
