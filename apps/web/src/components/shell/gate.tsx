'use client';

import type { ReactNode } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { usePathname } from 'next/navigation';

import { useAuth } from '@/contexts/AuthContext';
import { useCapabilities } from '@/hooks/useCapabilities';
import { buttonVariants } from '@/components/ui/button';
import { formatPrice } from '@/lib/format';
import { PLANS } from '@/lib/plans';
import { pageShellClass } from '@/components/ui/page-shell';
import { PageHeader } from '@/components/ui/page-header';
import { RouteLoading } from '@/components/layout/route-loading';
import { cn } from '@/lib/utils';
import { GatePreview } from './gate-client';
import { extensions } from '@/extensions';

/**
 * The gate on the account routes.
 *
 * A route that belongs to an account is not a dead end for an anonymous
 * visitor: it says what the account gives you, and it offers the two ways in.
 * The proxy used to bounce these routes to the login page, which threw away
 * the context - the visitor arrived at `/favorites` and was told to sign in,
 * without ever hearing what a favourite is.
 *
 * The gate renders only when the deployment really needs an account. Two
 * answers decide that, and both come from the backend rather than from a
 * guess:
 *
 * - `auth.jwt_enabled` - a deployment without JWT has no accounts at all, so
 *   there is nothing to sign in to;
 * - `auth.demo_user_bypass` - a deployment that hands every visitor a
 *   synthetic user already lets them through, so a gate would be a lie.
 *
 * While the answer is still in flight a signed-in visitor renders the page
 * at once, so the gate never flashes before the session answers; anyone else
 * sees the route's loading skeleton. The page is not mounted behind the
 * skeleton: an account route asks the backend for its data the moment it
 * mounts, and for the anonymous visitor every one of those requests answers
 * 401 behind a gate that was about to hide the page anyway.
 */

export interface AccountGateProps {
  /** The route key under `gate.routes` - `favorites`, `usage`, ... */
  route: string;
  children: ReactNode;
}

export function AccountGate({ route, children }: AccountGateProps) {
  const t = useTranslations('gate');
  const locale = useLocale();
  const pathname = usePathname();
  const { isAuthenticated, isLoading } = useAuth();
  const { capabilities, loading } = useCapabilities();

  if (isLoading || loading) {
    return isAuthenticated ? <>{children}</> : <RouteLoading />;
  }

  if (!capabilities?.auth) {
    return <>{children}</>;
  }

  if (isAuthenticated) {
    return <>{children}</>;
  }

  // A deployment that lets everybody in does not need the gate.
  if (capabilities.auth.demo_user_bypass) {
    return <>{children}</>;
  }

  // A deployment without accounts has nothing to sign in to. The account
  // page is not mounted: its JWT calls would answer 401 and the visitor would
  // read an API error instead of the state of the deployment.
  if (!capabilities.auth.jwt_enabled) {
    return (
      <div
        className={cn(pageShellClass('page', true), 'flex flex-col gap-6')}
        data-testid="gate-no-accounts"
      >
        <PageHeader
          title={t('noAccounts.title')}
          description={t('noAccounts.description')}
          actions={
            <a href={`/${locale}/search`} className={buttonVariants()}>
              {t('noAccounts.action')}
            </a>
          }
        />
      </div>
    );
  }

  const copy = t.raw(`routes.${route}`);
  const items = Array.isArray(copy?.items) ? (copy.items as string[]) : [];

  // The visitor came to a route that belongs to an account, so the two ways
  // in carry that route back: the sign-in sends them to the page they
  // asked for once the account exists.
  const back = encodeURIComponent(pathname || `/${locale}/${route}`);
  const signInHref = `/${locale}/auth/login?redirect=${back}`;
  const registerHref = `/${locale}/auth/register?redirect=${back}`;

  // The way out leaves the visitor on the public journey they already have,
  // with the same weight as the ways in: "not now" is an answer, not a
  // footnote.
  const notNowHref = `/${locale}/search`;
  // The plans, and what works without an account, are of this repository. A site of its own says
  // what an account is and offers the two ways in.
  const ofTheDemo = !extensions.site;
  const { free, hosted } = PLANS;
  const accountPrice = formatPrice(free.monthly, free.currency, locale);
  const hostedPrice = t('hostedPrice', {
    monthly: formatPrice(hosted.monthly, hosted.currency, locale),
    yearly: formatPrice(hosted.yearly, hosted.currency, locale),
  });
  const have = t.raw('have.items');
  const haveItems = Array.isArray(have) ? (have as string[]) : [];

  return (
    <div
      className={cn(
        pageShellClass('page', true),
        'grid grid-cols-1 content-start items-start gap-14 lg:grid-cols-[minmax(0,1fr)_420px]'
      )}
    >
      <div className="flex flex-col gap-5">
        <h1 className="m-0 text-section font-semibold">{copy?.title}</h1>
        <p className="m-0 max-w-xl text-body text-muted-foreground">{copy?.what}</p>

        {ofTheDemo && (
          <div className="flex max-w-xl flex-col gap-2">
            <h2 className="m-0 text-label font-medium text-foreground">{t('have.title')}</h2>
            <ul
              className="m-0 flex list-none flex-wrap gap-x-4 gap-y-1 p-0"
              data-testid="gate-have"
            >
              {haveItems.map((item) => (
                <li key={item} className="text-label text-muted-foreground">
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          {/* The one teal action: the account. */}
          <a href={registerHref} className={buttonVariants()}>
            {t('createAccount')}
          </a>
          <a href={signInHref} className={buttonVariants({ variant: 'outline' })}>
            {t('signIn')}
          </a>
          {ofTheDemo && (
            <a
              href={notNowHref}
              className={buttonVariants({ variant: 'outline' })}
              data-testid="gate-not-now"
            >
              {t('notNow')}
            </a>
          )}
          <GatePreview />
        </div>
        <p className="m-0 max-w-xl text-label text-muted-foreground">{t('kept')}</p>
      </div>

      {ofTheDemo && (
        <div className="overflow-hidden rounded-lg border border-border">
          <div className="flex items-baseline justify-between gap-3 border-b border-border bg-muted px-3.5 py-2.5">
            <span className="text-label font-medium text-foreground">{t('plan')}</span>
            <span className="font-mono text-label font-semibold" data-testid="gate-price">
              {accountPrice}
            </span>
          </div>
          <div className="border-b border-border px-3.5 py-2 text-annot text-muted-foreground">
            {t('afterSignIn')}
          </div>
          {items.map((item) => (
            <div key={item} className="border-b border-border px-3.5 py-2.75 text-app">
              {item}
            </div>
          ))}
          <p className="m-0 px-3.5 py-3 text-label text-muted-foreground">
            {t('note', { link: 'PropVector AI' })} {hostedPrice}
          </p>
        </div>
      )}
    </div>
  );
}
