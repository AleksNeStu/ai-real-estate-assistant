'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { LoadingState } from '@/components/ui/states';
import { applyPromptTemplate, listPromptTemplates } from '@/lib/api';
import { userErrorMessage } from '@/lib/api/error-message';
import type { PromptTemplateInfo } from '@/lib/types';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm } from '../tool-form';
import { useToolCall } from '../use-tool-call';

export function PromptTemplatesSection() {
  const t = useTranslations('pages.tools');
  const tError = useTranslations('error');
  const [templates, setTemplates] = useState<PromptTemplateInfo[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState('');
  const [variables, setVariables] = useState<Record<string, string>>({});
  const [output, setOutput] = useState('');
  const [copied, setCopied] = useState<'done' | 'failed' | null>(null);
  const call = useToolCall<string>();

  useEffect(() => {
    let mounted = true;
    listPromptTemplates()
      .then((items) => {
        if (!mounted) return;
        setTemplates(items);
        if (items.length) setSelectedId((prev) => prev || items[0].id);
      })
      .catch((failure: unknown) => {
        if (!mounted) return;
        setTemplates([]);
        setLoadError(userErrorMessage(failure, tError));
      });
    return () => {
      mounted = false;
    };
  }, [tError]);

  const selected = useMemo(
    () => templates?.find((template) => template.id === selectedId) ?? null,
    [templates, selectedId]
  );

  useEffect(() => {
    if (!selected) return;
    setVariables((prev) => {
      const next: Record<string, string> = {};
      for (const variable of selected.variables) next[variable.name] = prev[variable.name] ?? '';
      return next;
    });
    setOutput('');
  }, [selected]);

  useEffect(() => {
    if (call.data !== null) setOutput(call.data);
  }, [call.data]);

  const submit = () => {
    if (!selected) return;
    const missing = selected.variables.find(
      (variable) => variable.required && !(variables[variable.name] ?? '').trim()
    );
    if (missing) {
      call.invalid(t('validation.required', { field: missing.name }));
      return;
    }
    const vars: Record<string, string> = {};
    for (const variable of selected.variables) {
      const raw = (variables[variable.name] ?? '').trim();
      if (raw) vars[variable.name] = raw;
    }
    void call.run(async () => (await applyPromptTemplate(selected.id, vars)).rendered_text);
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(output);
      setCopied('done');
    } catch {
      setCopied('failed');
    }
    setTimeout(() => setCopied(null), 2000);
  };

  if (templates === null) {
    return (
      <div role="status" aria-label={t('templates.loading')}>
        <h2 className="text-h3 font-medium">{t('templates.title')}</h2>
        <LoadingState rows={2} />
      </div>
    );
  }

  return (
    <ToolForm
      title={t('templates.title')}
      description={t('templates.description')}
      onSubmit={submit}
      error={call.error ?? loadError}
      actions={
        <>
          <Button type="submit" disabled={!selected || call.loading}>
            {call.loading ? t('templates.generating') : t('templates.generate')}
          </Button>
          <Button type="button" variant="outline" disabled={!output} onClick={copy}>
            {copied === 'done' ? t('templates.copied') : t('templates.copy')}
          </Button>
          {copied === 'failed' ? (
            <span className="text-annot text-destructive" role="status">
              {t('templates.copyFailed')}
            </span>
          ) : copied === 'done' ? (
            <span className="sr-only" role="status">
              {t('templates.copied')}
            </span>
          ) : null}
        </>
      }
      output={
        output ? (
          <ToolOutput name="prompt_templates" raw={output}>
            <textarea
              className="w-full rounded-md border border-input bg-background p-3 text-app"
              rows={10}
              value={output}
              onChange={(e) => setOutput(e.target.value)}
              aria-label={t('templates.output')}
            />
          </ToolOutput>
        ) : null
      }
    >
      {templates.length === 0 && !loadError ? (
        <p className="m-0 text-app text-muted-foreground">{t('templates.empty')}</p>
      ) : (
        <select
          className="h-10 rounded-md border border-input bg-background px-3 text-app"
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          aria-label={t('templates.picker')}
        >
          {templates.map((template) => (
            <option key={template.id} value={template.id}>
              {template.title}
            </option>
          ))}
        </select>
      )}
      {selected ? (
        <>
          <p className="m-0 text-app text-muted-foreground">{selected.description}</p>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {selected.variables.map((variable) => (
              <ToolField
                key={variable.name}
                id={`template-var-${variable.name}`}
                label={`${variable.name}${variable.required ? ' *' : ''}`}
                placeholder={variable.example ? String(variable.example) : variable.description}
                value={variables[variable.name] ?? ''}
                onChange={(e) =>
                  setVariables((prev) => ({ ...prev, [variable.name]: e.target.value }))
                }
              />
            ))}
          </div>
        </>
      ) : null}
    </ToolForm>
  );
}
