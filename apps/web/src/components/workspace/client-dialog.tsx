'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Modal } from '@/components/ui/modal';
import { createClient, updateClient } from '@/lib/api';
import type { Client } from '@/lib/types';
import { cn } from '@/lib/utils';

import { FailureNote } from './failure';
import { Field, FIELD_CLASS } from './fields';
import { StepFields, stepOf } from './step-fields';

/** Add a client, or correct who one is. A new one needs a next step as well. */
export function ClientDialog({
  client,
  onClose,
  onSaved,
}: {
  client?: Client;
  onClose: () => void;
  onSaved: (saved: Client) => void;
}) {
  const t = useTranslations('workspace.clients');
  const tCommon = useTranslations('common');
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const said = (name: string) => String(form.get(name) ?? '').trim();
    const who = {
      name: said('name'),
      email: said('email') || null,
      phone: said('phone') || null,
    };
    setBusy(true);
    setFailed(null);
    try {
      onSaved(
        client
          ? await updateClient(client.id, who)
          : await createClient({ ...who, ...stepOf(form), note: said('note') || null })
      );
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={client ? t('editTitle') : t('add')}
      closeLabel={tCommon('close')}
    >
      <form method="post" onSubmit={submit} className="flex flex-col gap-4">
        <Field id="client-name" label={t('fields.name')}>
          <Input
            id="client-name"
            name="name"
            maxLength={255}
            defaultValue={client?.name}
            pattern=".*\S.*"
            autoComplete="off"
            required
            disabled={busy}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="client-email" label={t('fields.email')}>
            <Input
              id="client-email"
              name="email"
              type="email"
              maxLength={255}
              defaultValue={client?.email ?? ''}
              autoComplete="off"
              disabled={busy}
            />
          </Field>
          <Field id="client-phone" label={t('fields.phone')}>
            <Input
              id="client-phone"
              name="phone"
              type="tel"
              maxLength={50}
              defaultValue={client?.phone ?? ''}
              autoComplete="off"
              disabled={busy}
            />
          </Field>
        </div>
        {client ? null : (
          <>
            <StepFields disabled={busy} />
            <Field id="client-note" label={t('fields.note')}>
              <textarea
                id="client-note"
                name="note"
                rows={3}
                maxLength={5000}
                className={cn(FIELD_CLASS, 'h-auto py-2')}
                disabled={busy}
              />
            </Field>
          </>
        )}
        <FailureNote error={failed} />
        <Button type="submit" disabled={busy} className="self-start">
          {tCommon('save')}
        </Button>
      </form>
    </Modal>
  );
}
