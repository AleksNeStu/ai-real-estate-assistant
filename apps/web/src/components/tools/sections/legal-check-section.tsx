'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { legalCheckApi } from '@/lib/api';
import { ToolOutput } from '../tool-output';
import { ToolForm } from '../tool-form';
import { useToolCall } from '../use-tool-call';

export function LegalCheckSection() {
  const t = useTranslations('pages.tools');
  const [text, setText] = useState('');
  const call = useToolCall<Awaited<ReturnType<typeof legalCheckApi>>>();

  const submit = () => {
    if (!text.trim()) {
      call.invalid(t('validation.required', { field: t('legal.contract') }));
      return;
    }
    void call.run(() => legalCheckApi(text));
  };

  return (
    <ToolForm
      title={t('legal.title')}
      onSubmit={submit}
      error={call.error}
      hint={call.hint}
      actions={
        <Button type="submit" disabled={call.loading}>
          {call.loading ? t('legal.analyzing') : t('analyze')}
        </Button>
      }
      output={
        call.data ? (
          <ToolOutput name="legal_check" raw={call.data}>
            <p className="m-0">{t('fields.score', { value: call.data.score ?? '—' })}</p>
            <p className="m-0">
              {t('fields.risks', {
                value: Array.isArray(call.data.risks) ? call.data.risks.length : '—',
              })}
            </p>
          </ToolOutput>
        ) : null
      }
    >
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="legal-text" className="text-label text-muted-foreground">
          {t('legal.contract')}
        </Label>
        <textarea
          id="legal-text"
          className="rounded-md border border-input bg-background p-3 text-app"
          placeholder={t('legal.contract')}
          rows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </div>
    </ToolForm>
  );
}
