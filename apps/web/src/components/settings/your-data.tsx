'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Modal } from '@/components/ui/modal';
import { useAuth } from '@/contexts/AuthContext';
import { useRouter } from '@/i18n/navigation';
import { deleteAccount, downloadMyData } from '@/lib/api';

import { SettingsPanel, SettingsRow } from './settings-panel';

/** What a person can do with their data: take a copy, or have it deleted. */
export function YourData({ userEmail }: { userEmail: string | null }) {
  const t = useTranslations('settings');
  const tCommon = useTranslations('common');
  const { logout } = useAuth();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<'download' | 'delete' | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [typed, setTyped] = useState('');

  if (!userEmail) {
    return (
      <SettingsPanel title={t('privacy.title')} description={t('emailRequired')}>
        <div />
      </SettingsPanel>
    );
  }

  const run = async (what: 'download' | 'delete', action: () => Promise<void>) => {
    setBusy(true);
    setFailed(null);
    try {
      await action();
    } catch {
      setFailed(what);
    } finally {
      setBusy(false);
    }
  };

  const handleDownload = () =>
    run('download', async () => {
      const url = URL.createObjectURL(await downloadMyData());
      const link = document.createElement('a');
      link.href = url;
      link.download = 'my-data.json';
      link.click();
      URL.revokeObjectURL(url);
    });

  const handleDelete = () =>
    run('delete', async () => {
      await deleteAccount(typed);
      await logout();
      router.push('/');
    });

  const close = () => {
    setDeleting(false);
    setTyped('');
    setFailed(null);
  };

  return (
    <SettingsPanel title={t('privacy.title')}>
      <SettingsRow
        label={t('privacy.copy')}
        action={
          <Button variant="outline" onClick={handleDownload} disabled={busy}>
            {t('privacy.download')}
          </Button>
        }
      >
        <p className="m-0 text-app text-muted-foreground">{t('privacy.copyHint')}</p>
        {failed === 'download' ? (
          <p role="alert" className="m-0 text-app text-destructive">
            {t('privacy.downloadFailed')}
          </p>
        ) : null}
      </SettingsRow>

      <SettingsRow
        label={t('privacy.deletion')}
        action={
          <Button variant="outline" onClick={() => setDeleting(true)} disabled={busy}>
            {t('privacy.delete')}
          </Button>
        }
      >
        <p className="m-0 text-app text-muted-foreground">{t('privacy.deletionHint')}</p>
      </SettingsRow>

      <Modal
        open={deleting}
        onClose={close}
        title={t('privacy.deletion')}
        description={t('privacy.deletionHint')}
        closeLabel={tCommon('close')}
        footer={
          <>
            <Button variant="outline" onClick={close} disabled={busy}>
              {tCommon('cancel')}
            </Button>
            <Button
              variant="destructive"
              onClick={handleDelete}
              disabled={busy || typed.trim().toLowerCase() !== userEmail.toLowerCase()}
            >
              {t('privacy.deleteForGood')}
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-2">
          <Label htmlFor="delete-account-email">
            {t('privacy.typeAddress', { email: userEmail })}
          </Label>
          <Input
            id="delete-account-email"
            type="email"
            autoComplete="off"
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
          />
          {failed === 'delete' ? (
            <p role="alert" className="m-0 text-app text-destructive">
              {t('privacy.deleteFailed')}
            </p>
          ) : null}
        </div>
      </Modal>
    </SettingsPanel>
  );
}
