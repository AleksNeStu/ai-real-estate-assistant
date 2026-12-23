'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { PageHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { useAuth } from '@/contexts/AuthContext';
import { becomeAgent } from '@/lib/api';

import { FailureNote } from './failure';

/** An account from before, or one that came in through Google, starts here. */
export function BecomeAgent() {
  const t = useTranslations('workspace.become');
  const { refreshUser } = useAuth();
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const start = async () => {
    setBusy(true);
    setFailed(null);
    try {
      await becomeAgent();
      await refreshUser();
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  return (
    <div className={pageShellClass('app', true)}>
      <PageHeader title={t('title')} description={t('description')} />
      <div className="mt-6 flex flex-col items-start gap-3">
        <Button onClick={start} disabled={busy}>
          {t('action')}
        </Button>
        <FailureNote error={failed} />
      </div>
    </div>
  );
}
