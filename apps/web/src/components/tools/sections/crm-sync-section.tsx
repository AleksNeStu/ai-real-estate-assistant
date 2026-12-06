'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { crmSyncContactApi } from '@/lib/api';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm } from '../tool-form';
import { useToolCall } from '../use-tool-call';

export function CrmSyncSection() {
  const t = useTranslations('pages.tools');
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const call = useToolCall<{ id: string }>();

  const submit = () => {
    if (!name.trim()) {
      call.invalid(t('validation.required', { field: t('crm.name') }));
      return;
    }
    void call.run(() =>
      crmSyncContactApi(name.trim(), phone.trim() || undefined, email.trim() || undefined)
    );
  };

  return (
    <ToolForm
      title={t('crm.title')}
      onSubmit={submit}
      error={call.error}
      hint={call.hint}
      actions={
        <Button type="submit" disabled={call.loading}>
          {call.loading ? t('crm.syncing') : t('crm.sync')}
        </Button>
      }
      output={
        call.data ? (
          <ToolOutput name="crm_sync_contact" raw={{ contact_id: call.data.id }}>
            <p className="m-0">{t('fields.contactId', { id: call.data.id })}</p>
          </ToolOutput>
        ) : null
      }
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <ToolField
          id="crm-name"
          label={t('crm.name')}
          placeholder={t('crm.name')}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <ToolField
          id="crm-phone"
          label={t('crm.phone')}
          placeholder={t('crm.phone')}
          type="tel"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
        <ToolField
          id="crm-email"
          label={t('crm.email')}
          placeholder={t('crm.email')}
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </div>
    </ToolForm>
  );
}
