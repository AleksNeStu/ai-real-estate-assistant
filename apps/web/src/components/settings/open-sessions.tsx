'use client';

import { useCallback, useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { resolveLocale } from '@/lib/format';
import { endOtherSessions, endSession, getOpenSessions, type OpenSessions } from '@/lib/api';

import { SettingsPanel, SettingsRow } from './settings-panel';

/** The order matters: Edge and Opera call themselves Chrome, and Chrome calls itself Safari. */
const BROWSERS: [RegExp, string][] = [
  [/Edg/, 'Edge'],
  [/OPR/, 'Opera'],
  [/Firefox|FxiOS/, 'Firefox'],
  [/Chrome|CriOS/, 'Chrome'],
  [/Safari/, 'Safari'],
];
const SYSTEMS: [RegExp, string][] = [
  [/iPhone/, 'iPhone'],
  [/iPad/, 'iPad'],
  [/Android/, 'Android'],
  [/Windows/, 'Windows'],
  [/Mac OS/, 'macOS'],
  [/Linux/, 'Linux'],
];

/** "Chrome, Windows" - or nothing when the text names neither. */
export function deviceName(userAgent: string | null | undefined): string {
  const find = (names: [RegExp, string][]) =>
    names.find(([pattern]) => pattern.test(userAgent ?? ''))?.[1];
  return [find(BROWSERS), find(SYSTEMS)].filter(Boolean).join(', ');
}

/** Where the account is signed in, and the control that ends it there. */
export function OpenSessions({ userEmail }: { userEmail: string | null }) {
  const t = useTranslations('settings.sessions');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const [open, setOpen] = useState<OpenSessions | null>(null);
  const [failed, setFailed] = useState<'load' | 'end' | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setOpen(await getOpenSessions());
      setFailed(null);
    } catch {
      setFailed('load');
    }
  }, []);

  useEffect(() => {
    if (userEmail) void load();
  }, [userEmail, load]);

  if (!userEmail) return null;

  const end = async (action: () => Promise<void>) => {
    setBusy(true);
    try {
      await action();
      await load();
    } catch {
      setFailed('end');
    } finally {
      setBusy(false);
    }
  };

  const others = open?.sessions.filter((session) => !session.current) ?? [];

  return (
    <SettingsPanel
      title={t('title')}
      description={open ? t('hint', { minutes: open.ends_within_minutes }) : undefined}
      action={
        others.length > 1 ? (
          <Button variant="outline" size="sm" disabled={busy} onClick={() => end(endOtherSessions)}>
            {t('endOthers')}
          </Button>
        ) : null
      }
    >
      {failed ? (
        <div role="alert" className="flex flex-wrap items-center gap-3 py-3">
          <p className="m-0 text-app text-destructive">
            {t(failed === 'load' ? 'loadFailed' : 'endFailed')}
          </p>
          {failed === 'load' ? (
            <Button variant="outline" size="sm" onClick={load}>
              {tCommon('retry')}
            </Button>
          ) : null}
        </div>
      ) : null}
      {!open && !failed ? (
        <p className="m-0 py-3 text-app text-muted-foreground">{tCommon('loading')}</p>
      ) : null}
      {open?.sessions.map((session) => {
        const device = deviceName(session.user_agent) || t('unknownDevice');
        return (
          <SettingsRow
            key={session.id}
            label={device}
            action={
              session.current ? (
                <span className="text-app text-muted-foreground">{t('thisOne')}</span>
              ) : (
                <Button
                  variant="outline"
                  size="sm"
                  disabled={busy}
                  aria-label={t('endNamed', { device })}
                  onClick={() => end(() => endSession(session.id))}
                >
                  {t('end')}
                </Button>
              )
            }
          >
            <p className="m-0 text-app text-muted-foreground">
              {t('lastActive', {
                when: new Date(session.last_active_at).toLocaleString(resolveLocale(locale), {
                  dateStyle: 'medium',
                  timeStyle: 'short',
                }),
              })}
              {session.ip_address ? ` · ${session.ip_address}` : null}
            </p>
          </SettingsRow>
        );
      })}
    </SettingsPanel>
  );
}
