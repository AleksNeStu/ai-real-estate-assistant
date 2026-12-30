'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Modal } from '@/components/ui/modal';
import { LoadingState } from '@/components/ui/states';
import { getBrand, removeBrandLogo, setBrandLogo, updateBrand } from '@/lib/api';
import type { AgentBrand } from '@/lib/types';

import { FailureNote } from './failure';
import { Field } from './fields';

const LINES = ['company', 'person', 'phone', 'email'] as const;

/** Whose name, number and logo stand at the head of every report. */
export function BrandDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations('workspace.valuations.brand');
  const tCommon = useTranslations('common');
  const [brand, setBrand] = useState<AgentBrand | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getBrand().then(setBrand).catch(setFailed);
  }, []);

  const change = async (request: () => Promise<AgentBrand>, after?: () => void) => {
    setBusy(true);
    setFailed(null);
    try {
      setBrand(await request());
      after?.();
    } catch (error) {
      setFailed(error);
    } finally {
      setBusy(false);
    }
  };

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const said = Object.fromEntries(
      LINES.map((name) => [name, String(form.get(name) ?? '').trim() || null])
    );
    void change(() => updateBrand(said), onClose);
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={t('title')}
      description={t('hint')}
      closeLabel={tCommon('close')}
    >
      {!brand ? (
        failed ? (
          <FailureNote error={failed} />
        ) : (
          <LoadingState />
        )
      ) : (
        <form method="post" onSubmit={submit} className="flex flex-col gap-4">
          {LINES.map((name) => (
            <Field key={name} id={`brand-${name}`} label={t(name)}>
              <Input
                id={`brand-${name}`}
                name={name}
                type={name === 'email' ? 'email' : name === 'phone' ? 'tel' : 'text'}
                maxLength={name === 'phone' ? 50 : 200}
                defaultValue={brand[name] ?? ''}
                disabled={busy}
              />
            </Field>
          ))}
          <Field id="brand-logo" label={t('logo')} hint={brand.has_logo ? t('hasLogo') : t('logoHint')}>
            <Input
              id="brand-logo"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              aria-describedby="brand-logo-hint"
              disabled={busy}
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) void change(() => setBrandLogo(file));
              }}
            />
          </Field>
          {brand.has_logo ? (
            <Button
              type="button"
              variant="ghost"
              className="self-start"
              disabled={busy}
              onClick={() => void change(removeBrandLogo)}
            >
              {t('removeLogo')}
            </Button>
          ) : null}
          <FailureNote error={failed} />
          <Button type="submit" disabled={busy} className="self-start">
            {tCommon('save')}
          </Button>
        </form>
      )}
    </Modal>
  );
}
