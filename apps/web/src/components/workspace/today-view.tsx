'use client';

import { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { PageHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { EmptyState, LoadingState } from '@/components/ui/states';
import { useAuth } from '@/contexts/AuthContext';
import { useAgency } from '@/hooks/useAgency';
import { Link } from '@/i18n/navigation';
import { getToday } from '@/lib/api';
import { dayInWords, momentInWords } from '@/lib/day';
import { isAgent } from '@/lib/roles';
import type { ClientEnquiry, ClientSummary, Today, TodayItem, TodayReason } from '@/lib/types';

import { AnswerDialog } from './answer-dialog';
import { BecomeAgent } from './become-agent';
import { ClientDialog } from './client-dialog';
import { AboutListing, Contacts, ViewingAnswer } from './client-parts';
import { LoadFailure } from './failure';
import { StepDialog } from './step-fields';

/** Everybody the agent has to do something for today, and why. */
export function TodayView() {
  const { user } = useAuth();
  if (user && !isAgent(user)) return <BecomeAgent />;
  return <List />;
}

type Doing =
  | { what: 'answer'; client: ClientSummary; enquiry: ClientEnquiry }
  | { what: 'plan'; client: ClientSummary }
  | { what: 'add' };

function List() {
  const t = useTranslations('workspace.today');
  const tClients = useTranslations('workspace.clients');
  const locale = useLocale();
  const router = useRouter();
  const { looksOn } = useAgency();
  const [today, setToday] = useState<Today | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [doing, setDoing] = useState<Doing | null>(null);

  const load = useCallback(async () => {
    try {
      setToday(await getToday());
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  // A page left open over night is about yesterday.
  useEffect(() => {
    void load();
    window.addEventListener('focus', load);
    return () => window.removeEventListener('focus', load);
  }, [load]);

  const done = () => {
    setDoing(null);
    void load();
  };

  const add = looksOn ? undefined : (
    <Button variant="outline" onClick={() => setDoing({ what: 'add' })}>
      {tClients('add')}
    </Button>
  );

  return (
    <div className={pageShellClass('app', true)}>
      <PageHeader
        title={t('title')}
        description={today ? dayInWords(today.day, locale) : undefined}
        actions={add}
      />
      <div className="mt-6">
        {failed && !today ? (
          <LoadFailure error={failed} onRetry={() => void load()} />
        ) : !today ? (
          <LoadingState />
        ) : today.items.length ? (
          <>
            <p className="m-0 pb-3 text-label text-muted-foreground" role="status">
              {t('count', { count: today.items.length })}
            </p>
            <ul className="m-0 list-none border-t border-foreground p-0">
              {today.items.map((item) => (
                <Line
                  key={item.client.id}
                  item={item}
                  looksOn={looksOn}
                  onDo={setDoing}
                  onAnswered={() => void load()}
                />
              ))}
            </ul>
          </>
        ) : (
          <EmptyState
            title={t('empty')}
            description={
              today.next_on
                ? t('emptyUntil', { day: dayInWords(today.next_on, locale) })
                : t('emptyHint')
            }
          />
        )}
      </div>

      {doing?.what === 'answer' ? (
        <AnswerDialog
          client={doing.client}
          enquiry={doing.enquiry}
          onClose={() => setDoing(null)}
          onSaved={done}
        />
      ) : null}
      {doing?.what === 'plan' ? (
        <StepDialog client={doing.client} onClose={() => setDoing(null)} onSaved={done} />
      ) : null}
      {doing?.what === 'add' ? (
        <ClientDialog
          onClose={() => setDoing(null)}
          onSaved={(client) => router.push(`/${locale}/workspace/clients/${client.id}`)}
        />
      ) : null}
    </div>
  );
}

function Line({
  item: { client, reasons },
  looksOn,
  onDo,
  onAnswered,
}: {
  item: TodayItem;
  looksOn: boolean;
  onDo: (doing: Doing) => void;
  onAnswered: () => void;
}) {
  const t = useTranslations('workspace.today');
  // One answer is for every message of the client. The oldest one is quoted.
  const waiting = reasons.find((reason) => reason.kind === 'enquiry')?.enquiry;
  const due = reasons.some(({ kind }) => kind === 'step' || kind === 'liked');

  return (
    <li className="flex flex-col gap-3 border-b border-border py-4" data-testid="today-client">
      <div className="flex flex-col">
        <Link
          href={`/workspace/clients/${client.id}`}
          className="self-start break-words py-1 text-body font-medium text-foreground underline-offset-4 hover:underline"
        >
          {client.name}
        </Link>
        <Contacts client={client} />
      </div>
      <ul className="m-0 flex list-none flex-col gap-3 p-0">
        {reasons.map((reason) => (
          <li
            key={reason.enquiry?.id ?? reason.viewing?.id ?? reason.liked?.id ?? reason.kind}
            className="flex flex-col gap-1"
          >
            <Reason reason={reason} client={client} />
            {reason.kind === 'viewing_request' && reason.viewing && !looksOn ? (
              <ViewingAnswer viewing={reason.viewing} onAnswered={onAnswered} />
            ) : null}
          </li>
        ))}
      </ul>
      {looksOn ? null : waiting ? (
        <Button
          size="sm"
          className="self-start"
          onClick={() => onDo({ what: 'answer', client, enquiry: waiting })}
          aria-label={`${t('answer')}: ${client.name}`}
        >
          {t('answer')}
        </Button>
      ) : due ? (
        <Button
          size="sm"
          className="self-start"
          onClick={() => onDo({ what: 'plan', client })}
          aria-label={`${t('plan')}: ${client.name}`}
        >
          {t('plan')}
        </Button>
      ) : null}
    </li>
  );
}

/** Why the client is here, in one line, and what they said. */
function Reason({ reason, client }: { reason: TodayReason; client: ClientSummary }) {
  const t = useTranslations('workspace.today.reasons');
  const locale = useLocale();
  const { kind, enquiry, viewing, liked } = reason;
  const late = reason.days_late ?? 0;

  if (liked) {
    return (
      <>
        <span className="text-app font-medium text-success">
          {t('liked', { count: liked.liked_count })}
        </span>
        <Link
          href={`/workspace/shortlists/${liked.id}`}
          className="self-start break-words py-1 text-app text-foreground underline underline-offset-4"
        >
          {liked.name}
        </Link>
      </>
    );
  }

  const line = enquiry
    ? t('enquiry', { when: momentInWords(enquiry.created_at, locale) })
    : viewing
      ? t(kind === 'viewing' ? 'viewing' : 'viewing_request', {
          when: momentInWords(viewing.confirmed_datetime ?? viewing.proposed_datetime, locale),
        })
      : late
        ? t('late', { days: late })
        : t('step');
  const said = enquiry ? enquiry.message : viewing ? viewing.notes : (client.next_step ?? t('undecided'));

  return (
    <>
      <span className={late ? 'text-app font-medium text-warning' : 'text-app font-medium'}>
        {line}
      </span>
      {said ? (
        <p className="m-0 line-clamp-6 max-w-prose whitespace-pre-wrap break-words text-app text-foreground">
          {said}
        </p>
      ) : null}
      <AboutListing id={enquiry?.property_id ?? viewing?.property_id} />
    </>
  );
}
