'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { SectionHeader } from '@/components/ui/page-header';
import { inviteToAgency, takeInvitationBack } from '@/lib/api';
import { resolveLocale } from '@/lib/format';
import type { AgencyInvitation, AgencyInvitationLink, InvitedRole } from '@/lib/types';

import { AgencyFailure } from './agency-failure';
import { FIELD_CLASS } from './fields';

/**
 * The links an owner sends to the people they want in.
 *
 * The owner sends a link themselves, so it works where no mail is set up. Its
 * secret comes once, with the answer, and leaves the screen with the page.
 */
export function AgencyLinks({
  waiting,
  onChange,
}: {
  waiting: AgencyInvitation[];
  onChange: () => Promise<void>;
}) {
  const t = useTranslations('workspace.agency');
  const locale = useLocale();
  const [made, setMade] = useState<AgencyInvitationLink | null>(null);
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const day = (moment: string) => new Date(moment).toLocaleDateString(resolveLocale(locale));
  const address = made ? `${window.location.origin}/${locale}/workspace/join/${made.token}` : '';

  const change = async (request: () => Promise<void>) => {
    setBusy(true);
    setFailed(null);
    try {
      await request();
      await onChange();
    } catch (error) {
      setFailed(error);
    } finally {
      setBusy(false);
    }
  };

  const invite = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const role = String(new FormData(event.currentTarget).get('role')) as InvitedRole;
    void change(async () => {
      setCopied(false);
      setMade(await inviteToAgency(role));
    });
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(address);
      setCopied(true);
    } catch {
      // The browser keeps the clipboard to itself. The link is on the page.
    }
  };

  return (
    <section className="mt-12 flex flex-col gap-4" aria-label={t('links.title')}>
      <SectionHeader title={t('links.title')} description={t('links.description')} />
      <form method="post" onSubmit={invite} className="flex flex-wrap items-end gap-3">
        <div className="flex min-w-0 flex-1 basis-48 flex-col gap-1.5 sm:max-w-xs">
          <Label htmlFor="invited-role">{t('links.role')}</Label>
          <select id="invited-role" name="role" className={FIELD_CLASS} disabled={busy}>
            <option value="agent">{t('roles.agent')}</option>
            <option value="viewer">{t('roles.viewer')}</option>
          </select>
        </div>
        <Button type="submit" disabled={busy}>
          {t('links.create')}
        </Button>
      </form>
      <p className="m-0 text-label text-muted-foreground">{t('links.roleHint')}</p>
      <AgencyFailure error={failed} />
      {made ? (
        <div className="flex flex-col gap-1 border-y border-border py-3" role="status">
          <p className="m-0 text-app text-foreground">
            {t('links.ready', { date: day(made.expires_at) })}
          </p>
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
            <span
              className="min-w-0 break-all py-1 font-mono text-annot text-foreground"
              data-testid="agency-link"
            >
              {address}
            </span>
            <Button variant="outline" onClick={copy}>
              {copied ? t('links.copied') : t('links.copy')}
            </Button>
          </div>
        </div>
      ) : null}
      {waiting.length ? (
        <div className="flex flex-col gap-2">
          <h3 id="waiting-links" className="m-0 text-app font-medium text-foreground">
            {t('links.waiting')}
          </h3>
          <ul
            className="m-0 list-none border-t border-foreground p-0"
            aria-labelledby="waiting-links"
          >
            {waiting.map((link) => (
              <li
                key={link.id}
                className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b border-border py-2"
              >
                <span className="text-app text-foreground">
                  {t('links.line', {
                    role: t(`roles.${link.role}`),
                    date: day(link.expires_at),
                  })}
                </span>
                <Button
                  variant="ghost"
                  disabled={busy}
                  onClick={() =>
                    void change(async () => {
                      await takeInvitationBack(link.id);
                      if (made?.id === link.id) setMade(null);
                    })
                  }
                >
                  {t('links.takeBack')}
                </Button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
