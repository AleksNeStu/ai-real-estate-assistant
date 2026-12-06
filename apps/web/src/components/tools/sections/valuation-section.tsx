'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { valuationApi } from '@/lib/api';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm } from '../tool-form';
import { useToolCall } from '../use-tool-call';
import { toolMoney } from './format';

export function ValuationSection() {
  const t = useTranslations('pages.tools');
  const locale = useLocale();
  const [pid, setPid] = useState('');
  const call = useToolCall<{ estimated_value: number | null }>();

  const submit = () => {
    if (!pid.trim()) {
      call.invalid(t('validation.required', { field: t('propertyId') }));
      return;
    }
    void call.run(async () => {
      const res = await valuationApi({ property_id: pid.trim() });
      return { estimated_value: res.estimated_value ?? null };
    });
  };

  return (
    <ToolForm
      title={t('valuation.title')}
      onSubmit={submit}
      error={call.error}
      hint={call.hint}
      actions={
        <Button type="submit" disabled={call.loading}>
          {call.loading ? t('valuation.estimating') : t('valuation.estimate')}
        </Button>
      }
      output={
        call.data ? (
          <ToolOutput name="valuation" raw={call.data}>
            <p className="m-0">
              {t('fields.estimatedValue', {
                value: toolMoney(call.data.estimated_value, locale),
              })}
            </p>
          </ToolOutput>
        ) : null
      }
    >
      <ToolField
        id="valuation-pid"
        label={t('propertyId')}
        placeholder={t('propertyId')}
        value={pid}
        onChange={(e) => setPid(e.target.value)}
      />
    </ToolForm>
  );
}
