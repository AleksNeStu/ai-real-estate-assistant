'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { Button, buttonVariants } from '@/components/ui/button';
import { PageHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { LoadingState } from '@/components/ui/states';
import { useAuth } from '@/contexts/AuthContext';
import { ApiError, joinAgency, seeInvitation } from '@/lib/api';
import type { AgencyInvitationPreview } from '@/lib/types';

import { AgencyFailure } from './agency-failure';
import { LoadFailure } from './failure';

/** What a link opens, said before it is accepted. */
export function JoinView({ token }: { token: string }) {
  const t = useTranslations('workspace.join');
  const tRoles = useTranslations('workspace.agency.roles');
  const locale = useLocale();
  const router = useRouter();
  const { refreshUser } = useAuth();
  const [offered, setOffered] = useState<AgencyInvitationPreview | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setOffered(await seeInvitation(token));
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  const accept = async () => {
    setBusy(true);
    setFailed(null);
    try {
      await joinAgency(token);
      // The account may have become an agent's with it.
      await refreshUser();
      router.push(`/${locale}/workspace/agency`);
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  const dead = failed instanceof ApiError && failed.code === 'no_invitation';
  return (
    <div className={pageShellClass('app', true)}>
      {dead ? (
        <>
          <PageHeader title={t('dead.title')} description={t('dead.description')} />
          <Link
            href={`/${locale}/workspace/agency`}
            className={`${buttonVariants({ variant: 'outline' })} mt-6 self-start`}
          >
            {t('dead.action')}
          </Link>
        </>
      ) : offered ? (
        <>
          <PageHeader
            title={<span className="break-words">{t('title', { name: offered.agency_name })}</span>}
            description={t('role', { role: tRoles(offered.role) })}
          />
          <p className="m-0 mt-6 max-w-2xl text-app text-foreground">
            {t(`whatHappens.${offered.role}`)}
          </p>
          <p className="m-0 mt-3 max-w-2xl text-app text-foreground">{t('ownerSees')}</p>
          <div className="mt-6 flex flex-col items-start gap-3">
            <Button onClick={accept} disabled={busy}>
              {t('accept')}
            </Button>
            <AgencyFailure error={failed} />
          </div>
        </>
      ) : failed ? (
        <LoadFailure error={failed} onRetry={() => void load()} />
      ) : (
        <LoadingState />
      )}
    </div>
  );
}
