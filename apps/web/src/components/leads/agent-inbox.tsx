'use client';

import { useCallback, useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { ErrorState } from '@/components/ui/states';
import { useCapabilities } from '@/hooks/useCapabilities';
import { Link } from '@/i18n/navigation';
import {
  ApiError,
  getOwnAppointments,
  getOwnInquiries,
  updateAppointment,
  updateInquiry,
} from '@/lib/api';
import type { AgentInquiry, ViewingAppointment } from '@/lib/types';

/**
 * What visitors sent to this agent and is still without an answer.
 *
 * A message is answered by mail, so its button opens the letter and a second
 * one takes it off the list. A viewing is answered here: the visitor gets a
 * letter where the installation can send one, and where it cannot the agent is
 * told to write.
 *
 * An account without an agent profile receives no requests. It sees nothing.
 * Somebody who only looks on in their agency reads the requests and answers none.
 */

/** The API's own maximum. */
const PAGE_SIZE = 100;

interface Waiting {
  messages: AgentInquiry[];
  viewings: ViewingAppointment[];
}

export function AgentInbox({ looksOn = false }: { looksOn?: boolean }) {
  const t = useTranslations('pages.leads.inbox');
  const tCommon = useTranslations('common');
  const { capabilities } = useCapabilities();
  const [waiting, setWaiting] = useState<Waiting | null>(null);
  const [failed, setFailed] = useState<'load' | 'answer' | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    setFailed(null);
    try {
      const [unread, read, viewings] = await Promise.all([
        getOwnInquiries({ status: 'new', page_size: PAGE_SIZE }),
        getOwnInquiries({ status: 'read', page_size: PAGE_SIZE }),
        getOwnAppointments({ status: 'requested', page_size: PAGE_SIZE }),
      ]);
      setWaiting({ messages: [...unread.items, ...read.items], viewings: viewings.items });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) setFailed('load');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const answer = async (id: string, send: () => Promise<unknown>) => {
    setBusy(id);
    setFailed(null);
    try {
      await send();
      setWaiting((now) =>
        now && {
          messages: now.messages.filter((message) => message.id !== id),
          viewings: now.viewings.filter((viewing) => viewing.id !== id),
        }
      );
    } catch {
      setFailed('answer');
    } finally {
      setBusy(null);
    }
  };

  if (failed === 'load') {
    return <ErrorState title={t('loadFailed')} onRetry={load} retryLabel={tCommon('tryAgain')} />;
  }
  if (!waiting) return null;

  const { messages, viewings } = waiting;
  const count = messages.length + viewings.length;

  return (
    <section aria-labelledby="inbox-title" className="flex flex-col border-t border-foreground">
      <div className="flex items-baseline justify-between gap-3 py-3">
        <h2 id="inbox-title" className="m-0 text-body font-semibold text-foreground">
          {t('title')}
        </h2>
        <MonoAnnotation>{count}</MonoAnnotation>
      </div>

      {failed === 'answer' ? (
        <p role="alert" className="m-0 pb-3 text-app text-destructive">
          {t('answerFailed')}
        </p>
      ) : null}

      {count === 0 ? (
        <p className="m-0 pb-3 text-app text-muted-foreground">{t('empty')}</p>
      ) : null}

      <ul className="m-0 flex list-none flex-col p-0">
        {viewings.map((viewing) => (
          <Request
            key={viewing.id}
            name={viewing.client_name}
            email={viewing.client_email}
            phone={viewing.client_phone}
            propertyId={viewing.property_id}
            moment={viewing.proposed_datetime}
            kind={t('viewing')}
            text={viewing.notes}
          >
            {looksOn ? null : (
              <>
                <Button
                  size="sm"
                  disabled={busy !== null}
                  onClick={() =>
                    answer(viewing.id, () => updateAppointment(viewing.id, { status: 'confirmed' }))
                  }
                >
                  {t('confirm')}
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy !== null}
                  onClick={() =>
                    answer(viewing.id, () => updateAppointment(viewing.id, { status: 'cancelled' }))
                  }
                >
                  {t('decline')}
                </Button>
              </>
            )}
          </Request>
        ))}
        {messages.map((message) => (
          <Request
            key={message.id}
            name={message.name}
            email={message.email}
            phone={message.phone}
            propertyId={message.property_id}
            moment={message.created_at}
            kind={t('message')}
            text={message.message}
          >
            {looksOn ? null : (
              <>
                <Button size="sm" asChild>
                  <a href={`mailto:${message.email}`}>{t('reply')}</a>
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy !== null}
                  onClick={() =>
                    answer(message.id, () => updateInquiry(message.id, { status: 'responded' }))
                  }
                >
                  {t('answered')}
                </Button>
              </>
            )}
          </Request>
        ))}
      </ul>

      {viewings.length > 0 && capabilities ? (
        <p className="m-0 py-3 text-annot text-muted-foreground">
          {capabilities.email.enabled ? t('visitorIsTold') : t('visitorIsNotTold')}
        </p>
      ) : null}
    </section>
  );
}

interface RequestProps {
  name: string;
  email: string;
  phone?: string;
  propertyId?: string;
  /** When the viewing is asked for, or when the message was written. */
  moment: string;
  kind: string;
  text?: string;
  children: React.ReactNode;
}

function Request({
  name,
  email,
  phone,
  propertyId,
  moment,
  kind,
  text,
  children,
}: RequestProps) {
  const t = useTranslations('pages.leads.inbox');
  const locale = useLocale();
  const time = new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' });

  return (
    <li className="flex flex-col gap-3 border-t border-border py-4 md:flex-row md:items-start md:justify-between">
      <div className="flex min-w-0 flex-col gap-1">
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="text-body font-medium text-foreground">{name}</span>
          <MonoAnnotation>
            {kind} · {time.format(new Date(moment))}
          </MonoAnnotation>
        </div>
        {text ? (
          <p className="m-0 max-w-prose whitespace-pre-wrap break-words text-app text-foreground">
            {text}
          </p>
        ) : null}
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-app text-muted-foreground">
          <a className="break-all hover:underline" href={`mailto:${email}`}>
            {email}
          </a>
          {phone ? (
            <a className="hover:underline" href={`tel:${phone.replace(/[^+\d]/g, '')}`}>
              {phone}
            </a>
          ) : null}
          {propertyId ? (
            <Link
              className="hover:underline"
              href={`/property/${encodeURIComponent(propertyId)}`}
            >
              {t('listing')}
            </Link>
          ) : null}
        </div>
      </div>
      <div className="flex shrink-0 flex-wrap gap-2">{children}</div>
    </li>
  );
}
