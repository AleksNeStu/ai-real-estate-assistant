'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { locationAnalysisApi } from '@/lib/api';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm } from '../tool-form';
import { useToolCall } from '../use-tool-call';

export function LocationAnalysisSection() {
  const t = useTranslations('pages.tools');
  const [pid, setPid] = useState('');
  const call = useToolCall<Awaited<ReturnType<typeof locationAnalysisApi>>>();

  const submit = () => {
    if (!pid.trim()) {
      call.invalid(t('validation.required', { field: t('propertyId') }));
      return;
    }
    void call.run(() => locationAnalysisApi(pid.trim()));
  };

  return (
    <ToolForm
      title={t('location.title')}
      onSubmit={submit}
      error={call.error}
      hint={call.hint}
      actions={
        <Button type="submit" disabled={call.loading}>
          {call.loading ? t('location.analyzing') : t('analyze')}
        </Button>
      }
      output={
        call.data ? (
          <ToolOutput name="location_analysis" raw={call.data}>
            <p className="m-0">{t('fields.city', { value: call.data.city ?? '—' })}</p>
            <p className="m-0">
              {t('fields.neighborhood', { value: call.data.neighborhood ?? '—' })}
            </p>
            <p className="m-0 font-mono">
              {t('fields.latLon', { lat: call.data.lat ?? '—', lon: call.data.lon ?? '—' })}
            </p>
          </ToolOutput>
        ) : null
      }
    >
      <ToolField
        id="location-pid"
        label={t('propertyId')}
        placeholder={t('propertyId')}
        value={pid}
        onChange={(e) => setPid(e.target.value)}
      />
    </ToolForm>
  );
}
