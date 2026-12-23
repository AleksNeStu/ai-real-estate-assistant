'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { Heart } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { PageHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { ErrorState, LoadingState } from '@/components/ui/states';
import { getShortlist, shareShortlist, stopSharingShortlist } from '@/lib/api';
import { resolveLocale } from '@/lib/format';
import type { Shortlist } from '@/lib/types';

import { FailureNote, useFailure } from './failure';
import { useListingWords } from './listing-line';

/** One shortlist, for the agent who made it: its link, and what the client liked. */
export function ShortlistView({ id }: { id: string }) {
  const t = useTranslations('workspace.shortlist');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const words = useListingWords();
  const failure = useFailure();
  const [shortlist, setShortlist] = useState<Shortlist | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setShortlist(await getShortlist(id));
      setFailed(null);
    } catch (error) {
      setFailed(failure(error));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  // The client answers while this page stands open in another tab, so it asks
  // again when the agent comes back to it.
  useEffect(() => {
    void load();
    window.addEventListener('focus', load);
    return () => window.removeEventListener('focus', load);
  }, [load]);

  if (!shortlist) {
    return (
      <div className={pageShellClass('app', true)}>
        {failed ? (
          <ErrorState title={failed} onRetry={() => void load()} retryLabel={tCommon('retry')} />
        ) : (
          <LoadingState />
        )}
      </div>
    );
  }

  const address = (token: string) => `${window.location.origin}/${locale}/shortlist/${token}`;

  const changeLink = async (change: () => Promise<string | null>) => {
    setBusy(true);
    setFailed(null);
    try {
      const token = await change();
      setShortlist({ ...shortlist, share_token: token });
      return token;
    } catch (error) {
      setFailed(failure(error));
      return null;
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    const token = await changeLink(() => shareShortlist(id));
    if (!token) return;
    try {
      await navigator.clipboard.writeText(address(token));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // The browser keeps the clipboard to itself. The link is on the page.
    }
  };

  const takeBack = () =>
    changeLink(async () => {
      await stopSharingShortlist(id);
      return null;
    });

  return (
    <div className={pageShellClass('app', true)}>
      <Link
        href={`/${locale}/workspace`}
        className="mb-4 self-start py-1 text-app text-muted-foreground underline underline-offset-4 hover:text-foreground"
      >
        {t('back')}
      </Link>
      <PageHeader
        title={<span className="break-words">{shortlist.name}</span>}
        description={t('description')}
        actions={
          <Button onClick={copy} disabled={busy}>
            {copied ? t('copied') : t('copyLink')}
          </Button>
        }
      />
      {shortlist.share_token ? (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-y border-border py-2">
          <a
            className="min-w-0 break-all py-1 font-mono text-annot text-foreground underline"
            href={address(shortlist.share_token)}
            data-testid="shortlist-link"
          >
            {address(shortlist.share_token)}
          </a>
          <Button variant="ghost" onClick={takeBack} disabled={busy}>
            {t('takeBack')}
          </Button>
        </div>
      ) : null}
      <div className="mt-3">
        <FailureNote>{failed}</FailureNote>
      </div>
      <ul className="m-0 mt-6 list-none border-t border-foreground p-0">
        {shortlist.items.map((item) => (
          <li
            key={item.id}
            className="flex flex-col gap-0.5 border-b border-border py-3"
            data-testid="shortlist-item"
          >
            <span className="break-words text-app font-medium text-foreground">
              {words.title(item.property)}
            </span>
            <span className="font-mono text-app text-foreground">{words.price(item.property)}</span>
            <span className="break-words text-label text-muted-foreground">
              {[words.place(item.property), words.facts(item.property)].filter(Boolean).join(' · ')}
            </span>
            {item.liked ? (
              <span className="mt-1 inline-flex items-center gap-1.5 text-app font-medium text-success">
                <Heart className="size-4 fill-current" aria-hidden="true" />
                {item.reacted_at
                  ? t('likedOn', {
                      date: new Date(item.reacted_at).toLocaleDateString(resolveLocale(locale)),
                    })
                  : t('liked')}
              </span>
            ) : (
              <span className="mt-1 text-label text-muted-foreground">{t('noAnswer')}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
