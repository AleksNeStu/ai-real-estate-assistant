'use client';

import { useId, useState } from 'react';
import { KeyRound } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Modal } from '@/components/ui/modal';
import { forgetOwnModelKey, saveOwnModelKey, useOwnModelKey } from '@/lib/model-key';

interface OwnKeyProps {
  /** `capabilities.llm.own_key_providers`; empty means the deployment has it off. */
  providers: { id: string; label: string }[];
  /** Called after a key is saved, so a refused question can be asked again. */
  onSaved?: () => void;
  variant?: 'ghost' | 'outline';
}

/**
 * Answer with the visitor's own provider key.
 *
 * Without a key it is one button that opens the form; with one it says whose
 * account answers and how to take the key away.
 */
export function OwnKey({ providers, onSaved, variant = 'ghost' }: OwnKeyProps) {
  const t = useTranslations('model.ownKey');
  const own = useOwnModelKey();
  const [open, setOpen] = useState(false);
  const [provider, setProvider] = useState('');
  const [key, setKey] = useState('');
  const providerId = useId();
  const keyId = useId();
  const noteId = useId();

  if (providers.length === 0) return null;

  if (own) {
    const label = providers.find((item) => item.id === own.provider)?.label ?? own.provider;
    return (
      <span
        data-testid="own-key-active"
        className="flex flex-wrap items-center gap-x-2 text-annot text-muted-foreground"
      >
        <span>{t('active', { provider: label })}</span>
        <Button type="button" variant="ghost" size="sm" onClick={forgetOwnModelKey}>
          {t('forget')}
        </Button>
      </span>
    );
  }

  const close = () => {
    setOpen(false);
    setKey('');
  };
  const chosen = provider || providers[0].id;

  return (
    <>
      <Button
        type="button"
        variant={variant}
        size="sm"
        className="gap-2"
        data-testid="own-key-open"
        onClick={() => setOpen(true)}
      >
        <KeyRound className="size-3.5" aria-hidden="true" />
        {t('open')}
      </Button>
      <Modal
        open={open}
        onClose={close}
        title={t('title')}
        description={t('intro')}
        closeLabel={t('cancel')}
      >
        <form
          method="post"
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            const value = key.trim();
            if (!value) return;
            saveOwnModelKey({ provider: chosen, key: value });
            close();
            onSaved?.();
          }}
        >
          <div className="space-y-1.5">
            <Label htmlFor={providerId}>{t('provider')}</Label>
            <select
              id={providerId}
              value={chosen}
              onChange={(event) => setProvider(event.target.value)}
              className="h-10 w-full rounded-md border border-input bg-background px-3 text-app text-foreground focus-visible:outline-2 focus-visible:outline-ring"
            >
              {providers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={keyId}>{t('key')}</Label>
            <Input
              id={keyId}
              type="password"
              autoComplete="off"
              spellCheck={false}
              required
              minLength={8}
              value={key}
              onChange={(event) => setKey(event.target.value)}
              aria-describedby={noteId}
            />
            <p id={noteId} className="m-0 text-annot text-muted-foreground">
              {t('privacy')}
            </p>
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <Button type="button" variant="ghost" onClick={close}>
              {t('cancel')}
            </Button>
            <Button type="submit" disabled={key.trim().length < 8}>
              {t('save')}
            </Button>
          </div>
        </form>
      </Modal>
    </>
  );
}
