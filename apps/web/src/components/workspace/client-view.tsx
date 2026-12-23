'use client';

import { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Modal } from '@/components/ui/modal';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader, SectionHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { LoadingState } from '@/components/ui/states';
import { useAgency } from '@/hooks/useAgency';
import { Link } from '@/i18n/navigation';
import { addClientNote, deleteClient, deleteClientNote, getClient } from '@/lib/api';
import { momentInWords } from '@/lib/day';
import type { Client, ClientEnquiry } from '@/lib/types';
import { cn } from '@/lib/utils';

import { AnswerDialog } from './answer-dialog';
import { ClientDialog } from './client-dialog';
import { AboutListing, Contacts, ViewingAnswer } from './client-parts';
import { Step } from './clients-view';
import { FailureNote, LoadFailure } from './failure';
import { Field, FIELD_CLASS } from './fields';
import { StepDialog } from './step-fields';

const WAITING = ['new', 'read'];

/** The card of a client: what happens next, what they asked, and what was noted. */
export function ClientView({ id }: { id: string }) {
  const t = useTranslations('workspace.clients');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const { looksOn } = useAgency();
  const [client, setClient] = useState<Client | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [open, setOpen] = useState<'edit' | 'plan' | 'delete' | ClientEnquiry | null>(null);

  const load = useCallback(async () => {
    try {
      setClient(await getClient(id));
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  const done = () => {
    setOpen(null);
    void load();
  };

  if (!client) {
    return (
      <div className={pageShellClass('app', true)}>
        {failed ? <LoadFailure error={failed} onRetry={() => void load()} /> : <LoadingState />}
      </div>
    );
  }

  return (
    <div className={pageShellClass('app', true)}>
      <Link
        href="/workspace/clients"
        className="mb-4 self-start py-1 text-app text-muted-foreground underline underline-offset-4 hover:text-foreground"
      >
        {t('title')}
      </Link>
      <PageHeader
        title={<span className="break-words">{client.name}</span>}
        actions={
          looksOn ? undefined : (
            <Button variant="outline" onClick={() => setOpen('edit')}>
              {tCommon('edit')}
            </Button>
          )
        }
      />
      <div className="mt-2">
        <Contacts client={client} />
      </div>
      <FailureNote error={failed} />

      <section className="mt-8 flex flex-col gap-3" aria-label={t('next')}>
        <SectionHeader
          title={t('next')}
          actions={
            looksOn ? undefined : (
              <Button onClick={() => setOpen('plan')}>
                {client.status === 'open' ? t('plan') : t('reopen')}
              </Button>
            )
          }
        />
        <div data-testid="next-step">
          <Step client={client} locale={locale} />
        </div>
      </section>

      {client.viewings.length ? (
        <section className="mt-10 flex flex-col gap-3" aria-label={t('viewings')}>
          <SectionHeader title={t('viewings')} />
          <ul className="m-0 list-none border-t border-foreground p-0">
            {client.viewings.map((viewing) => (
              <li key={viewing.id} className="flex flex-col gap-1 border-b border-border py-3">
                <span className="text-app font-medium text-foreground">
                  {momentInWords(viewing.confirmed_datetime ?? viewing.proposed_datetime, locale)}
                </span>
                <MonoAnnotation>{t(`viewingStatus.${viewing.status}`)}</MonoAnnotation>
                {viewing.notes ? <Said>{viewing.notes}</Said> : null}
                <AboutListing id={viewing.property_id} />
                {viewing.status === 'requested' && !looksOn ? (
                  <ViewingAnswer viewing={viewing} onAnswered={() => void load()} />
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {client.enquiries.length ? (
        <section className="mt-10 flex flex-col gap-3" aria-label={t('messages')}>
          <SectionHeader title={t('messages')} />
          <ul className="m-0 list-none border-t border-foreground p-0">
            {client.enquiries.map((enquiry) => (
              <li key={enquiry.id} className="flex flex-col gap-1 border-b border-border py-3">
                <MonoAnnotation>
                  {[enquiry.name, momentInWords(enquiry.created_at, locale)].join(' · ')}
                </MonoAnnotation>
                <Said>{enquiry.message}</Said>
                <AboutListing id={enquiry.property_id} />
                {WAITING.includes(enquiry.status) && !looksOn ? (
                  <Button size="sm" className="self-start" onClick={() => setOpen(enquiry)}>
                    {t('answer')}
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <Notes client={client} looksOn={looksOn} onChange={load} />

      {looksOn ? null : (
        <Button
          variant="ghost"
          className="mt-10 self-start text-destructive"
          onClick={() => setOpen('delete')}
        >
          {t('delete')}
        </Button>
      )}

      {open === 'edit' ? (
        <ClientDialog client={client} onClose={() => setOpen(null)} onSaved={done} />
      ) : null}
      {open === 'plan' ? (
        <StepDialog client={client} onClose={() => setOpen(null)} onSaved={done} />
      ) : null}
      {open === 'delete' ? <DeleteDialog client={client} onClose={() => setOpen(null)} /> : null}
      {open && typeof open === 'object' ? (
        <AnswerDialog
          client={client}
          enquiry={open}
          onClose={() => setOpen(null)}
          onSaved={done}
        />
      ) : null}
    </div>
  );
}

function Said({ children }: { children: React.ReactNode }) {
  return (
    <p className="m-0 max-w-prose whitespace-pre-wrap break-words text-app text-foreground">
      {children}
    </p>
  );
}

function Notes({
  client,
  looksOn,
  onChange,
}: {
  client: Client;
  looksOn: boolean;
  onChange: () => Promise<void>;
}) {
  const t = useTranslations('workspace.clients');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const [text, setText] = useState('');
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const change = async (request: () => Promise<unknown>) => {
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

  const write = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!text.trim()) return;
    void change(async () => {
      await addClientNote(client.id, text.trim());
      setText('');
    });
  };

  if (looksOn && !client.notes.length) return null;
  return (
    <section className="mt-10 flex flex-col gap-3" aria-label={t('notes')}>
      <SectionHeader title={t('notes')} />
      {looksOn ? null : (
        <form onSubmit={write} className="flex flex-col gap-3">
          <Field id="new-note" label={t('fields.note')}>
            <textarea
              id="new-note"
              rows={3}
              maxLength={5000}
              value={text}
              onChange={(event) => setText(event.target.value)}
              className={cn(FIELD_CLASS, 'h-auto py-2')}
              disabled={busy}
            />
          </Field>
          <Button type="submit" variant="outline" disabled={busy} className="self-start">
            {t('addNote')}
          </Button>
        </form>
      )}
      <FailureNote error={failed} />
      <ul className="m-0 list-none border-t border-foreground p-0 empty:hidden">
        {client.notes.map((note) => {
          const when = momentInWords(note.created_at, locale);
          return (
            <li
              key={note.id}
              className="flex items-start justify-between gap-3 border-b border-border py-3"
              data-testid="note"
            >
              <div className="flex min-w-0 flex-col gap-1">
                <MonoAnnotation>
                  {note.kind === 'answer' ? `${t('answerSent')} · ${when}` : when}
                </MonoAnnotation>
                <Said>{note.text}</Said>
              </div>
              {looksOn ? null : (
                <Button
                  variant="ghost"
                  disabled={busy}
                  onClick={() => void change(() => deleteClientNote(client.id, note.id))}
                  aria-label={`${tCommon('delete')}: ${when}`}
                >
                  {tCommon('delete')}
                </Button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function DeleteDialog({ client, onClose }: { client: Client; onClose: () => void }) {
  const t = useTranslations('workspace.clients');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const router = useRouter();
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const forget = async () => {
    setBusy(true);
    setFailed(null);
    try {
      await deleteClient(client.id);
      router.push(`/${locale}/workspace/clients`);
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={t('deleteTitle', { name: client.name })}
      description={t('deleteHint')}
      closeLabel={tCommon('close')}
    >
      <div className="flex flex-col items-start gap-3">
        <FailureNote error={failed} />
        <Button variant="destructive" onClick={forget} disabled={busy}>
          {t('delete')}
        </Button>
      </div>
    </Modal>
  );
}
