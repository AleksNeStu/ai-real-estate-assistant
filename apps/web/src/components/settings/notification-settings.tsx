'use client';

import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { getNotificationSettings, sendTestLetter, updateNotificationSettings } from '@/lib/api';
import type { NotificationSettings as Settings } from '@/lib/types';

import { SettingsPanel, SettingsRow } from './settings-panel';

const DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];
const FREQUENCIES = ['instant', 'daily', 'weekly'] as const;
const FIELD = 'h-8 rounded-md border border-input bg-background px-2 font-mono text-label';

/**
 * The letters about saved searches: whether they come, about what, and when.
 *
 * Every control here changes what the alerts do. A setting nothing reads does
 * not belong on the page.
 */
export function NotificationSettings({ userEmail }: { userEmail: string | null }) {
  const t = useTranslations('settings');
  const tWeekdays = useTranslations('shellComponents.weekdays');
  const [settings, setSettings] = useState<Settings | null>(null);
  const [failedToLoad, setFailedToLoad] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; failed: boolean } | null>(null);

  const load = useCallback(async () => {
    setFailedToLoad(false);
    try {
      setSettings(await getNotificationSettings());
    } catch {
      setFailedToLoad(true);
    }
  }, []);

  useEffect(() => {
    if (userEmail) load();
  }, [userEmail, load]);

  if (!userEmail || !settings) {
    const text = !userEmail
      ? t('emailRequired')
      : t(failedToLoad ? 'notifications.loadFailed' : 'notifications.loadingSettings');
    return (
      <SettingsPanel title={t('notifications.title')} description={text}>
        {failedToLoad ? (
          <Button className="my-4" variant="outline" size="sm" onClick={load}>
            {t('notifications.retry')}
          </Button>
        ) : (
          <div />
        )}
      </SettingsPanel>
    );
  }

  const change = (part: Partial<Settings>) => setSettings({ ...settings, ...part });
  const on = settings.email_enabled && settings.saved_search_enabled;

  const run = async (action: () => Promise<{ text: string; failed: boolean }>) => {
    setBusy(true);
    setMessage(null);
    try {
      setMessage(await action());
    } catch {
      setMessage({ text: t('error'), failed: true });
    } finally {
      setBusy(false);
    }
  };

  const save = () =>
    run(async () => {
      const { unsubscribed_at: _, ...changes } = settings;
      setSettings(await updateNotificationSettings(changes));
      return { text: t('saved'), failed: false };
    });

  const test = () =>
    run(async () => {
      const { sent, reason } = await sendTestLetter();
      if (sent) return { text: t('notifications.testSent', { email: userEmail }), failed: false };
      return {
        text: t(reason === 'no_mail_server' ? 'notifications.noMail' : 'notifications.testFailed'),
        failed: true,
      };
    });

  const toggle = (id: string, label: string, checked: boolean, onChange: (on: boolean) => void) => (
    <SettingsRow
      label={
        <Label htmlFor={id} className="cursor-pointer">
          {label}
        </Label>
      }
      action={
        <input
          type="checkbox"
          id={id}
          className="h-4 w-4 rounded border-border"
          checked={checked}
          disabled={id !== 'alerts' && !on}
          onChange={(event) => onChange(event.target.checked)}
        />
      }
    />
  );

  const time = (field: 'daily_digest_time' | 'quiet_hours_start' | 'quiet_hours_end', label: string) => (
    <SettingsRow label={<Label htmlFor={field}>{label}</Label>}>
      <input
        type="time"
        id={field}
        className={FIELD}
        disabled={!on}
        value={settings[field] ?? ''}
        onChange={(event) =>
          change({ [field]: event.target.value || (field === 'daily_digest_time' ? '09:00' : null) })
        }
      />
    </SettingsRow>
  );

  return (
    <div className="flex flex-col gap-8">
      <SettingsPanel title={t('notifications.title')} description={t('notifications.description')}>
        {toggle('alerts', t('notifications.alerts'), on, (value) =>
          change({ email_enabled: value, saved_search_enabled: value })
        )}
        {toggle('new_listings', t('notifications.newListings'), settings.new_listings_enabled, (value) =>
          change({ new_listings_enabled: value })
        )}
        {toggle('price_drops', t('notifications.priceDrops'), settings.price_alerts_enabled, (value) =>
          change({ price_alerts_enabled: value })
        )}
        <SettingsRow
          label={<Label htmlFor="threshold">{t('notifications.priceDropThreshold')}</Label>}
        >
          <input
            type="number"
            id="threshold"
            min={0}
            max={100}
            step={0.5}
            className={`${FIELD} w-24`}
            disabled={!on || !settings.price_alerts_enabled}
            value={settings.price_drop_threshold}
            onChange={(event) => change({ price_drop_threshold: Number(event.target.value) })}
          />
        </SettingsRow>
      </SettingsPanel>

      <SettingsPanel title={t('notifications.when')}>
        <SettingsRow label={<Label htmlFor="frequency">{t('notifications.alertFrequency')}</Label>}>
          <select
            id="frequency"
            className={FIELD}
            disabled={!on}
            value={settings.alert_frequency}
            onChange={(event) =>
              change({ alert_frequency: event.target.value as Settings['alert_frequency'] })
            }
          >
            {FREQUENCIES.map((frequency) => (
              <option key={frequency} value={frequency}>
                {t(`notifications.${frequency}`)}
              </option>
            ))}
          </select>
        </SettingsRow>
        {settings.alert_frequency === 'weekly' ? (
          <SettingsRow label={<Label htmlFor="weekday">{t('notifications.weeklyDigestDay')}</Label>}>
            <select
              id="weekday"
              className={FIELD}
              disabled={!on}
              value={settings.weekly_digest_day}
              onChange={(event) => change({ weekly_digest_day: event.target.value })}
            >
              {DAYS.map((day) => (
                <option key={day} value={day}>
                  {tWeekdays(day)}
                </option>
              ))}
            </select>
          </SettingsRow>
        ) : null}
        {settings.alert_frequency === 'instant'
          ? null
          : time('daily_digest_time', t('notifications.digestTime'))}
        {time('quiet_hours_start', t('notifications.quietHoursStart'))}
        {time('quiet_hours_end', t('notifications.quietHoursEnd'))}
      </SettingsPanel>

      <div className="flex flex-wrap items-center justify-end gap-4">
        {message ? (
          <MonoAnnotation tone={message.failed ? 'destructive' : 'success'}>
            <span role={message.failed ? 'alert' : 'status'}>{message.text}</span>
          </MonoAnnotation>
        ) : null}
        <Button variant="outline" onClick={test} disabled={busy}>
          {t('notifications.sendTest')}
        </Button>
        <Button onClick={save} disabled={busy}>
          {t('notifications.savePreferences')}
        </Button>
      </div>
    </div>
  );
}
