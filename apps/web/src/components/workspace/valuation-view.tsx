'use client';

import { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { ExtensionSlot } from '@/components/extension-slot';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Modal } from '@/components/ui/modal';
import { PageHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { LoadingState } from '@/components/ui/states';
import { useAgency } from '@/hooks/useAgency';
import { Link } from '@/i18n/navigation';
import {
  deleteValuation,
  getValuation,
  leaveDeedOut,
  shareValuation,
  stopSharingValuation,
  takeDeedBackIn,
  valuationPaper,
} from '@/lib/api';
import { dayInWords } from '@/lib/day';
import { flatAddress } from '@/lib/flat-address';
import { resolveLocale } from '@/lib/format';
import type { Deed, DeedValuation } from '@/lib/types';

import { FailureNote, LoadFailure } from './failure';
import { Field } from './fields';
import { ValuationReport } from './valuation-report';

/** A valuation for its agent: leave deeds out with a reason, print it, send its link. */
export function ValuationView({ id }: { id: string }) {
  const t = useTranslations('workspace.valuations');
  const tReport = useTranslations('valuationReport');
  const locale = useLocale();
  const router = useRouter();
  const { looksOn } = useAgency();
  const [valuation, setValuation] = useState<DeedValuation | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [leaving, setLeaving] = useState<Deed | null>(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    try {
      setValuation(await getValuation(id));
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!valuation) {
    return (
      <div className={pageShellClass('app', true)}>
        {failed ? <LoadFailure error={failed} onRetry={() => void load()} /> : <LoadingState />}
      </div>
    );
  }

  const change = async (request: () => Promise<DeedValuation>): Promise<DeedValuation | null> => {
    setBusy(true);
    setFailed(null);
    try {
      const changed = await request();
      setValuation(changed);
      return changed;
    } catch (error) {
      setFailed(error);
      return null;
    } finally {
      setBusy(false);
    }
  };

  const address = (token: string) => `${window.location.origin}/${locale}/valuation-report/${token}`;

  const copy = async () => {
    const shared = await change(() => shareValuation(id));
    if (!shared?.share_token) return;
    try {
      await navigator.clipboard.writeText(address(shared.share_token));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // The browser keeps the clipboard to itself. The link is on the page.
    }
  };

  const forget = async () => {
    setBusy(true);
    try {
      await deleteValuation(id);
      router.push(`/${locale}/workspace/valuations`);
    } catch (error) {
      setDeleting(false);
      setFailed(error);
      setBusy(false);
    }
  };

  const act = looksOn
    ? undefined
    : (deed: Deed) =>
        deed.left_out ? (
          <Button
            variant="ghost"
            size="sm"
            disabled={busy}
            onClick={() => void change(() => takeDeedBackIn(id, deed.id))}
            aria-label={`${t('takeBackIn')}: ${deed.address}`}
          >
            {t('takeBackIn')}
          </Button>
        ) : (
          <Button
            variant="ghost"
            size="sm"
            disabled={busy}
            onClick={() => setLeaving(deed)}
            aria-label={`${t('leaveOut')}: ${deed.address}`}
          >
            {t('leaveOut')}
          </Button>
        );
  const area = new Intl.NumberFormat(resolveLocale(locale)).format(valuation.area_sqm);

  return (
    <div className={pageShellClass('app', true)}>
      <Link
        href="/workspace/valuations"
        className="mb-4 self-start py-1 text-app text-muted-foreground underline underline-offset-4 hover:text-foreground"
      >
        {t('title')}
      </Link>
      <PageHeader
        title={<span className="break-words">{flatAddress(valuation)}</span>}
        description={tReport('flat', { area, day: dayInWords(valuation.valued_on, locale, 'long') })}
      />
      <div className="mt-4 flex flex-wrap gap-2">
        {looksOn ? null : (
          <Button onClick={copy} disabled={busy}>
            {copied ? t('copied') : t('copyLink')}
          </Button>
        )}
        {(['pl', 'en'] as const).map((language) => (
          <Button key={language} variant="outline" asChild>
            <a href={valuationPaper(id, language)} download>
              {t(`paper.${language}`)}
            </a>
          </Button>
        ))}
      </div>
      {valuation.share_token ? (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-y border-border py-2">
          <a
            className="min-w-0 break-all py-1 font-mono text-annot text-foreground underline"
            href={address(valuation.share_token)}
            data-testid="valuation-link"
          >
            {address(valuation.share_token)}
          </a>
          {looksOn ? null : (
            <Button
              variant="ghost"
              disabled={busy}
              onClick={() => void change(() => stopSharingValuation(id))}
            >
              {t('takeBack')}
            </Button>
          )}
        </div>
      ) : null}
      <div className="my-4">
        <FailureNote error={failed} />
      </div>
      <ValuationReport figures={valuation} act={act} />
      <ExtensionSlot name="valuation" valuation={valuation} looksOn={looksOn} />
      {looksOn ? null : (
        <Button
          variant="ghost"
          className="mt-10 self-start text-destructive"
          onClick={() => setDeleting(true)}
        >
          {t('delete')}
        </Button>
      )}

      {leaving ? (
        <ReasonDialog
          deed={leaving}
          onClose={() => setLeaving(null)}
          onReason={async (reason) => {
            await leaveDeedOut(id, leaving.id, reason).then(setValuation);
            setLeaving(null);
          }}
        />
      ) : null}
      {deleting ? (
        <Modal
          open
          onClose={() => setDeleting(false)}
          title={t('deleteTitle')}
          description={t('deleteHint')}
          closeLabel={t('keep')}
        >
          <Button variant="destructive" onClick={forget} disabled={busy}>
            {t('delete')}
          </Button>
        </Modal>
      ) : null}
    </div>
  );
}

/** A deed is never left out in silence: whoever reads the report reads why. */
function ReasonDialog({
  deed,
  onClose,
  onReason,
}: {
  deed: Deed;
  onClose: () => void;
  onReason: (reason: string) => Promise<void>;
}) {
  const t = useTranslations('workspace.valuations');
  const tCommon = useTranslations('common');
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const reason = String(new FormData(event.currentTarget).get('reason') ?? '').trim();
    setBusy(true);
    setFailed(null);
    try {
      await onReason(reason);
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={t('leaveOut')}
      description={deed.address}
      closeLabel={tCommon('close')}
    >
      <form method="post" onSubmit={submit} className="flex flex-col gap-4">
        <Field id="reason" label={t('reason')} hint={t('reasonHint')}>
          <Input
            id="reason"
            name="reason"
            minLength={3}
            maxLength={300}
            pattern="\s*\S.*\S.*"
            placeholder={t('reasonExample')}
            aria-describedby="reason-hint"
            required
            disabled={busy}
          />
        </Field>
        <FailureNote error={failed} />
        <Button type="submit" disabled={busy} className="self-start">
          {t('leaveOut')}
        </Button>
      </form>
    </Modal>
  );
}
