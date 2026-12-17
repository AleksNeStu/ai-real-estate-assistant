'use client';

import { useCallback, useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { LedgerRow } from '@/components/ui/ledger';
import { MonoAnnotation, type MonoTone } from '@/components/ui/mono-annotation';
import { SettingsPanel } from '@/components/settings/settings-panel';
import { getLiveModels } from '@/lib/api';
import type { LiveProviderModels } from '@/lib/types';

/**
 * What the providers serve right now.
 *
 * The catalogue above is a claim: a hand-written list of the models a
 * provider serves. It goes stale - a provider retires a model or ships a
 * new one, and the catalogue keeps naming the old ones. This panel is the
 * other half: the providers are asked, and the answer is shown next to the
 * claim.
 *
 * Three numbers on a row: the models the provider serves today, the
 * catalogue names it no longer offers, and the models it offers that the
 * catalogue does not name. The last two are the drift; the first is the
 * truth.
 *
 * A provider that cannot be asked says why. An empty list would read like
 * a provider that serves nothing, and that is a different fact.
 */

/** The tone of a provider's answer. */
export function liveTone(state: LiveProviderModels | undefined): MonoTone {
  if (!state) return 'neutral';
  if (!state.reachable) return 'destructive';
  if (state.gone.length > 0) return 'warning';
  return 'success';
}

export interface LiveModelsPanelProps {
  className?: string;
}

export function LiveModelsPanel({ className }: LiveModelsPanelProps) {
  const t = useTranslations('pages.settings.models.live');
  const [states, setStates] = useState<LiveProviderModels[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ask = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const answer = await getLiveModels();
      setStates(answer);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  return (
    <SettingsPanel
      title={t('title')}
      description={t('description')}
      action={
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={ask}
          disabled={loading}
          className="h-7 shrink-0 px-2.5 text-annot"
        >
          {loading ? t('asking') : t('ask')}
        </Button>
      }
      className={className}
    >
      {error ? <p className="py-2 text-app text-destructive">{error}</p> : null}

      {!states && !error ? (
        <p className="py-4 text-app text-muted-foreground">{t('idle')}</p>
      ) : null}

      {states && states.length === 0 ? (
        <p className="py-4 text-app text-muted-foreground">{t('empty')}</p>
      ) : null}

      {states && states.length > 0 ? (
        <div className="hidden gap-4 pb-2 pt-2.5 text-annot text-muted-foreground lg:grid lg:grid-cols-[minmax(0,1fr)_90px_120px_120px]">
          <span>{t('columns.provider')}</span>
          <span>{t('columns.served')}</span>
          <span>{t('columns.gone')}</span>
          <span>{t('columns.new')}</span>
        </div>
      ) : null}

      {states?.map((state) => (
        <LedgerRow
          key={state.provider}
          className="grid-cols-1 gap-x-4 gap-y-1.5 lg:grid-cols-[minmax(0,1fr)_90px_120px_120px] lg:items-center"
        >
          <div className="min-w-0">
            <span className="text-app text-foreground">{state.display_name}</span>
            <MonoAnnotation tone={liveTone(state)} className="block">
              {state.reachable
                ? t('served', { count: state.models.length })
                : t('unreachable')}
            </MonoAnnotation>
            {state.reachable && state.models.length > 0 ? (
              <span className="mt-1 block break-words text-annot text-muted-foreground">
                {state.models.join(' · ')}
              </span>
            ) : null}
            {!state.reachable && state.error ? (
              <span className="mt-1 block text-annot text-muted-foreground">{state.error}</span>
            ) : null}
          </div>

          <div>
            <MonoAnnotation>{state.models.length}</MonoAnnotation>
          </div>

          <div>
            <MonoAnnotation tone={state.gone.length > 0 ? 'warning' : 'neutral'}>
              {state.gone.length > 0 ? state.gone.join(' · ') : '—'}
            </MonoAnnotation>
          </div>

          <div>
            <MonoAnnotation tone={state.new.length > 0 ? 'success' : 'neutral'}>
              {state.new.length > 0 ? state.new.join(' · ') : '—'}
            </MonoAnnotation>
          </div>
        </LedgerRow>
      ))}
    </SettingsPanel>
  );
}
