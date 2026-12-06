'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { enrichAddressApi } from '@/lib/api';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm } from '../tool-form';
import { useToolCall } from '../use-tool-call';

export function EnrichAddressSection() {
  const t = useTranslations('pages.tools');
  const [address, setAddress] = useState('');
  const call = useToolCall<Awaited<ReturnType<typeof enrichAddressApi>>>();

  const submit = () => {
    if (!address.trim()) {
      call.invalid(t('validation.required', { field: t('enrich.address') }));
      return;
    }
    void call.run(() => enrichAddressApi(address.trim()));
  };

  return (
    <ToolForm
      title={t('enrich.title')}
      onSubmit={submit}
      error={call.error}
      hint={call.hint}
      actions={
        <Button type="submit" disabled={call.loading}>
          {call.loading ? t('enrich.enriching') : t('enrich.enrich')}
        </Button>
      }
      output={
        call.data ? (
          <ToolOutput name="enrich_address" raw={call.data.data}>
            <p className="m-0">{t('fields.address', { value: call.data.address ?? '—' })}</p>
          </ToolOutput>
        ) : null
      }
    >
      <ToolField
        id="enrich-address"
        label={t('enrich.address')}
        placeholder={t('enrich.address')}
        value={address}
        onChange={(e) => setAddress(e.target.value)}
      />
    </ToolForm>
  );
}
