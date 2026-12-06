'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { priceAnalysisApi } from '@/lib/api';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm } from '../tool-form';
import { useToolCall } from '../use-tool-call';
import { toolCount, toolMoney } from './format';

export function PriceAnalysisSection() {
  const t = useTranslations('pages.tools');
  const locale = useLocale();
  const [query, setQuery] = useState('');
  const call = useToolCall<Awaited<ReturnType<typeof priceAnalysisApi>>>();

  const submit = () => {
    if (!query.trim()) {
      call.invalid(t('validation.required', { field: t('price.query') }));
      return;
    }
    void call.run(() => priceAnalysisApi(query.trim()));
  };

  return (
    <ToolForm
      title={t('price.title')}
      onSubmit={submit}
      error={call.error}
      hint={call.hint}
      actions={
        <Button type="submit" disabled={call.loading}>
          {call.loading ? t('price.analyzing') : t('analyze')}
        </Button>
      }
      output={
        call.data ? (
          <ToolOutput name="price_analysis" raw={call.data}>
            <p className="m-0">
              {t('fields.count', { value: toolCount(call.data.count, locale) })}
            </p>
            <p className="m-0">
              {t('fields.averagePrice', { value: toolMoney(call.data.average_price, locale) })}
            </p>
            <p className="m-0">
              {t('fields.medianPrice', { value: toolMoney(call.data.median_price, locale) })}
            </p>
          </ToolOutput>
        ) : null
      }
    >
      <ToolField
        id="price-query"
        label={t('price.query')}
        placeholder={t('price.query')}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
    </ToolForm>
  );
}
