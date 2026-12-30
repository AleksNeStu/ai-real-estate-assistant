'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Modal } from '@/components/ui/modal';
import { planNextStep } from '@/lib/api';
import { dayAhead } from '@/lib/day';
import type { ClientStatus, ClientSummary, NextStep } from '@/lib/types';

import { FailureNote } from './failure';
import { Choice, Field } from './fields';

const STATES: ClientStatus[] = ['open', 'won', 'lost'];

/** What the fields below say. An open client has both the step and its day. */
export function stepOf(form: FormData): NextStep {
  const status = String(form.get('status')) as ClientStatus;
  if (status !== 'open') return { status };
  return {
    status,
    next_step: String(form.get('next_step') ?? '').trim(),
    next_on: String(form.get('next_on') ?? ''),
  };
}

/** What happens next and on which day, or how it ended. The browser asks for both. */
export function StepFields({
  step,
  disabled,
}: {
  step?: Pick<ClientSummary, 'next_step' | 'next_on'>;
  disabled?: boolean;
}) {
  const t = useTranslations('workspace.clients');
  const [status, setStatus] = useState<ClientStatus>('open');
  const today = dayAhead(0);
  // A day that has passed is why the agent is here.
  const day = step?.next_on && step.next_on > today ? step.next_on : dayAhead(1);

  return (
    <>
      <Field id="step-status" label={t('fields.status')}>
        <Choice
          id="step-status"
          name="status"
          value={status}
          onChange={(event) => setStatus(event.target.value as ClientStatus)}
          options={STATES.map((state) => [state, t(`statusChoice.${state}`)] as const)}
          disabled={disabled}
        />
      </Field>
      {status === 'open' ? (
        <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto]">
          <Field id="next-step" label={t('fields.next_step')}>
            <Input
              id="next-step"
              name="next_step"
              maxLength={300}
              defaultValue={step?.next_step ?? ''}
              placeholder={t('stepExample')}
              pattern=".*\S.*"
              required
              disabled={disabled}
            />
          </Field>
          <Field id="next-on" label={t('fields.next_on')}>
            <Input
              id="next-on"
              name="next_on"
              type="date"
              min={today}
              defaultValue={day}
              required
              disabled={disabled}
            />
          </Field>
        </div>
      ) : null}
    </>
  );
}

/** Say what happens next with a client. */
export function StepDialog({
  client,
  onClose,
  onSaved,
}: {
  client: ClientSummary;
  onClose: () => void;
  onSaved: () => void;
}) {
  const t = useTranslations('workspace.clients');
  const tCommon = useTranslations('common');
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const step = stepOf(new FormData(event.currentTarget));
    setBusy(true);
    setFailed(null);
    try {
      await planNextStep(client.id, step);
      onSaved();
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={t('planTitle', { name: client.name })}
      closeLabel={tCommon('close')}
    >
      <form method="post" onSubmit={submit} className="flex flex-col gap-4">
        <StepFields step={client} disabled={busy} />
        <FailureNote error={failed} />
        <Button type="submit" disabled={busy} className="self-start">
          {tCommon('save')}
        </Button>
      </form>
    </Modal>
  );
}
