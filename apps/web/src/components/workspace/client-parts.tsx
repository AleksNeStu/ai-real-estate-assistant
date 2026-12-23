'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { useCapabilities } from '@/hooks/useCapabilities';
import { Link } from '@/i18n/navigation';
import { updateAppointment } from '@/lib/api';
import { momentInWords } from '@/lib/day';
import type { ClientSummary, ClientViewing } from '@/lib/types';

import { FailureNote } from './failure';

/** How to reach a client: one touch writes, the other one calls. */
export function Contacts({ client }: { client: Pick<ClientSummary, 'email' | 'phone'> }) {
  const { email, phone } = client;
  if (!email && !phone) return null;
  return (
    <div className="flex flex-wrap gap-x-4 text-app text-muted-foreground">
      {email ? (
        <a className="break-all py-1 hover:underline" href={`mailto:${email}`}>
          {email}
        </a>
      ) : null}
      {phone ? (
        <a className="py-1 hover:underline" href={`tel:${phone.replace(/[^+\d]/g, '')}`}>
          {phone}
        </a>
      ) : null}
    </div>
  );
}

/** The listing of the catalogue a request is about. */
export function AboutListing({ id }: { id?: string | null }) {
  const t = useTranslations('workspace.clients');
  if (!id) return null;
  return (
    <Link
      className="self-start py-1 text-app text-foreground underline underline-offset-4"
      href={`/property/${encodeURIComponent(id)}`}
    >
      {t('listing')}
    </Link>
  );
}

/** Say yes or no to a viewing. The visitor gets a letter where one can be sent. */
export function ViewingAnswer({
  viewing,
  onAnswered,
}: {
  viewing: ClientViewing;
  onAnswered: () => void;
}) {
  const t = useTranslations('workspace.clients');
  const locale = useLocale();
  const { capabilities } = useCapabilities();
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const when = momentInWords(viewing.proposed_datetime, locale);

  const answer = async (status: 'confirmed' | 'cancelled') => {
    setBusy(true);
    setFailed(null);
    try {
      await updateAppointment(viewing.id, { status });
      onAnswered();
    } catch (error) {
      setFailed(error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <Button
          size="sm"
          disabled={busy}
          onClick={() => void answer('confirmed')}
          aria-label={`${t('confirm')}: ${when}`}
        >
          {t('confirm')}
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={busy}
          onClick={() => void answer('cancelled')}
          aria-label={`${t('decline')}: ${when}`}
        >
          {t('decline')}
        </Button>
      </div>
      {capabilities ? (
        <p className="m-0 text-label text-muted-foreground">
          {capabilities.email.enabled ? t('visitorIsTold') : t('visitorIsNotTold')}
        </p>
      ) : null}
      <FailureNote error={failed} />
    </div>
  );
}
