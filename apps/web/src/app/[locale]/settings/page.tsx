'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { AccountGate } from '@/components/shell/gate';
import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import { ErrorState } from '@/components/ui/states';
import { IdentitySettings } from '@/components/settings/identity-settings';
import { ModelSettings } from '@/components/settings/model-settings';
import { TaskModelSettings } from '@/components/settings/task-model-settings';
import { ModelCatalogue, LocalRuntimeNote } from '@/components/settings/model-catalogue';
import { LiveModelsPanel } from '@/components/settings/live-models';
import { NotificationSettings } from '@/components/settings/notification-settings';
import { ProfileSettings } from '@/components/settings/profile-settings';
import { OpenSessions } from '@/components/settings/open-sessions';
import { YourData } from '@/components/settings/your-data';
import { BuyerMemorySettings } from '@/components/settings/buyer-memory-settings';
import { useAuth } from '@/contexts/AuthContext';
import { useCapabilities } from '@/hooks/useCapabilities';
import { getModelsCatalog, ApiError } from '@/lib/api';
import type { ModelProviderCatalog } from '@/lib/types';
import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';

/**
 * The settings screen.
 *
 * Five things about the account, and only one of them is on the screen at a
 * time: the tab strip is a row of labels with a rule under the one that is
 * open - the same shape the analytics console draws.
 *
 * The Models tab is the instrument of the route: the per-task picker over
 * the catalogue, the catalogue itself with its context size and its price
 * per million tokens, and the probe that says whether a provider answers.
 */

const TABS = ['identity', 'models', 'notifications', 'profile', 'privacy'] as const;
type Tab = (typeof TABS)[number];

export default function SettingsPage() {
  const t = useTranslations('pages.settings');
  const tCommon = useTranslations('common');
  const { user, isAuthenticated } = useAuth();
  const { capabilities } = useCapabilities();
  const [tab, setTab] = useState<Tab>('models');
  const [catalog, setCatalog] = useState<ModelProviderCatalog[] | null>(null);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogRefreshing, setCatalogRefreshing] = useState(false);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [requestId, setRequestId] = useState<string | undefined>(undefined);

  /**
   * The account the session proved.
   *
   * The identity is the row behind the session token - the backend resolves
   * it from the token on every request, so the browser never asserts one.
   * A deployment that hands every visitor a synthetic user has no account to
   * scope (the synthetic user is shared by everybody), so there the rows
   * that need an account are not offered: the backend would answer 401 for
   * them.
   */
  const userEmail =
    isAuthenticated && capabilities?.auth.demo_user_bypass !== true ? (user?.email ?? null) : null;

  const fetchCatalog = async (mode: 'initial' | 'refresh' = 'initial') => {
    if (mode === 'initial') {
      setCatalogLoading(true);
    } else {
      setCatalogRefreshing(true);
    }
    setCatalogError(null);
    setRequestId(undefined);
    try {
      const data = await getModelsCatalog();
      setCatalog(data);
    } catch (err) {
      let msg = t('models.loadFailed');
      let reqId: string | undefined = undefined;

      if (err instanceof ApiError) {
        msg = err.message;
        reqId = err.request_id;
      } else if (err instanceof Error) {
        msg = err.message;
      }

      if (mode === 'initial') {
        setCatalog(null);
      }
      setCatalogError(msg);
      setRequestId(reqId);
    } finally {
      if (mode === 'initial') {
        setCatalogLoading(false);
      } else {
        setCatalogRefreshing(false);
      }
    }
  };

  useEffect(() => {
    fetchCatalog('initial');
  }, []);

  const renderPanel = () => {
    switch (tab) {
      case 'identity':
        return <IdentitySettings userEmail={userEmail} />;
      case 'models':
        return (
          <div className="flex flex-col gap-8">
            <TaskModelSettings catalog={catalog} userEmail={userEmail} />
            <ModelSettings catalog={catalogLoading ? null : catalog} userEmail={userEmail} />
            {catalogLoading ? (
              <MonoAnnotation>{t('loadingModelCatalog')}</MonoAnnotation>
            ) : catalogError ? (
              <ErrorState
                title={t('models.failedToLoadCatalog')}
                description={catalogError}
                onRetry={() => fetchCatalog('initial')}
                retryLabel={tCommon('retry')}
              />
            ) : catalog && catalog.length > 0 ? (
              <>
                <ModelCatalogue catalog={catalog} />
                <LocalRuntimeNote />
              </>
            ) : (
              <MonoAnnotation>{t('models.noModels')}</MonoAnnotation>
            )}
            <LiveModelsPanel />
          </div>
        );
      case 'notifications':
        return <NotificationSettings userEmail={userEmail} />;
      case 'profile':
        return <ProfileSettings userEmail={userEmail} />;
      case 'privacy':
        return (
          <div className="flex flex-col gap-8">
            <YourData userEmail={userEmail} />
            <OpenSessions userEmail={userEmail} />
            <BuyerMemorySettings />
          </div>
        );
      default:
        return null;
    }
  };

  return (
    <AccountGate route="settings">
      <div className={cn(pageShellClass('app', true), 'gap-5')}>
        <PageHeader
          title={t('title')}
          description={t('description')}
          actions={
            tab === 'models' ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => fetchCatalog(catalog ? 'refresh' : 'initial')}
                disabled={catalogLoading || catalogRefreshing}
              >
                {catalogRefreshing ? t('models.refreshing') : t('models.refreshCatalog')}
              </Button>
            ) : null
          }
        />

        <div
          role="tablist"
          aria-label={t('tabs.label')}
          className="flex flex-wrap gap-x-6 border-b border-border"
        >
          {TABS.map((id) => {
            const isActive = id === tab;
            return (
              <button
                key={id}
                type="button"
                role="tab"
                id={`settings-tab-${id}`}
                aria-selected={isActive}
                aria-controls="settings-panel"
                onClick={() => setTab(id)}
                className={[
                  '-mb-px shrink-0 whitespace-nowrap border-b-2 py-2.5 text-app font-medium transition-colors focus-visible:outline-2 focus-visible:outline-ring',
                  isActive
                    ? 'border-foreground text-foreground'
                    : 'border-transparent text-muted-foreground hover:text-foreground',
                ].join(' ')}
              >
                {t(`tabs.${id}`)}
              </button>
            );
          })}
        </div>

        <div id="settings-panel" role="tabpanel" aria-labelledby={`settings-tab-${tab}`}>
          {renderPanel()}
        </div>

        {requestId ? <MonoAnnotation>request_id={requestId}</MonoAnnotation> : null}
      </div>
    </AccountGate>
  );
}
