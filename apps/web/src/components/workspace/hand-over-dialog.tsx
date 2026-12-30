'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Modal } from '@/components/ui/modal';
import { handListingsOver } from '@/lib/api';
import type { AgencyMember, HandOver } from '@/lib/types';

import { AgencyFailure } from './agency-failure';
import { Choice, Field } from './fields';

/** Somebody leaves, and an owner gives their listings to a colleague. */
export function HandOverDialog({
  giver,
  members,
  nameOf,
  onClose,
  onHanded,
}: {
  giver: AgencyMember;
  members: AgencyMember[];
  nameOf: (member: AgencyMember) => string;
  onClose: () => void;
  onHanded: () => void;
}) {
  const t = useTranslations('workspace.agency.handOver');
  const tCommon = useTranslations('common');
  const [done, setDone] = useState<(HandOver & { to: string }) | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const receivers = members.filter((other) => other.id !== giver.id && other.role !== 'viewer');

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const to = String(new FormData(event.currentTarget).get('to'));
    const receiver = receivers.find((other) => other.id === to);
    if (!receiver) return;
    setBusy(true);
    setFailed(null);
    try {
      setDone({ ...(await handListingsOver(giver.id, to)), to: nameOf(receiver) });
      onHanded();
    } catch (error) {
      setFailed(error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={<span className="break-words">{t('title', { name: nameOf(giver) })}</span>}
      description={t('description')}
      closeLabel={tCommon('close')}
    >
      {done ? (
        <div className="flex flex-col items-start gap-3">
          <div role="status" className="flex flex-col gap-1 break-words text-app text-foreground">
            <p className="m-0">{t('moved', { count: done.moved, to: done.to })}</p>
            {done.stayed ? (
              <p className="m-0">{t('stayed', { count: done.stayed, to: done.to })}</p>
            ) : null}
          </div>
          <Button onClick={onClose}>{tCommon('close')}</Button>
        </div>
      ) : receivers.length ? (
        <form method="post" onSubmit={submit} className="flex flex-col items-start gap-4">
          <Field id="hand-over-to" label={t('to')} className="w-full">
            <Choice
              id="hand-over-to"
              name="to"
              options={receivers.map((other) => [other.id, nameOf(other)])}
              disabled={busy}
            />
          </Field>
          <AgencyFailure error={failed} />
          <Button type="submit" disabled={busy}>
            {t('action')}
          </Button>
        </form>
      ) : (
        <p className="m-0 text-app text-foreground">{t('nobody')}</p>
      )}
    </Modal>
  );
}
