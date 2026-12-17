'use client';

import { useTranslations } from 'next-intl';
import { CheckCircle2, FileText, Loader2 } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';

export interface RegisterPanelProps {
  registerCity: string;
  onRegisterCityChange: (value: string) => void;
  registerSourceName: string;
  onRegisterSourceNameChange: (value: string) => void;
  registerNote: string;
  registeredName: string;
  loading: boolean;
  onRegisterSource: () => void;
}

/**
 * The register panel: the official price register, registered as a source.
 *
 * The register is not fetched here: the source is registered, and its sync
 * reads the register for the city the source names.
 */
export function RegisterPanel({
  registerCity,
  onRegisterCityChange,
  registerSourceName,
  onRegisterSourceNameChange,
  registerNote,
  registeredName,
  loading,
  onRegisterSource,
}: RegisterPanelProps) {
  const t = useTranslations('pages.admin.dataSources');

  return (
    <div className="flex flex-col gap-4">
      <h2 className="m-0 flex items-center gap-2 text-app font-semibold text-foreground">
        <FileText className="size-4" aria-hidden="true" />
        {t('register.title')}
      </h2>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="registerCity" className="text-app font-medium text-foreground">
          {t('register.city')}
        </label>
        <input
          id="registerCity"
          type="text"
          placeholder={t('register.cityPlaceholder')}
          value={registerCity}
          onChange={(e) => onRegisterCityChange(e.target.value)}
          disabled={loading}
          className="rounded-md border border-border bg-background px-3 py-2 text-app"
        />
        <MonoAnnotation>{t('register.cityHint')}</MonoAnnotation>
      </div>

      <MonoAnnotation>{t(`register.${registerNote}`)}</MonoAnnotation>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="registerSourceName" className="text-app font-medium text-foreground">
          {t('import.sourceName')}
        </label>
        <input
          id="registerSourceName"
          type="text"
          placeholder={t('register.sourceNamePlaceholder')}
          value={registerSourceName}
          onChange={(e) => onRegisterSourceNameChange(e.target.value)}
          disabled={loading}
          className="rounded-md border border-border bg-background px-3 py-2 text-app"
        />
      </div>

      <div>
        <Button onClick={onRegisterSource} disabled={loading}>
          {loading ? (
            <>
              <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
              {t('register.registering')}
            </>
          ) : (
            <>
              <FileText className="mr-2 size-4" aria-hidden="true" />
              {t('register.action')}
            </>
          )}
        </Button>
      </div>

      {registeredName ? (
        <div className="flex items-start gap-3 border-t border-border pt-4">
          <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
          <p className="m-0 min-w-0 flex-1 text-app text-foreground">
            {t('register.created', { name: registeredName })}
          </p>
        </div>
      ) : null}
    </div>
  );
}
