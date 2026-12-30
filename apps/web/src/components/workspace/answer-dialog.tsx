'use client';

import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Modal } from '@/components/ui/modal';
import { useAuth } from '@/contexts/AuthContext';
import { answerClient, getProperty } from '@/lib/api';
import { letterTo, replyDraft } from '@/lib/reply-draft';
import type { ClientEnquiry, ClientSummary, Property } from '@/lib/types';
import { cn } from '@/lib/utils';

import { FailureNote } from './failure';
import { Field, FIELD_CLASS } from './fields';
import { StepFields, stepOf } from './step-fields';

/**
 * Answer a client.
 *
 * The letter leaves from the agent's own mail, so the client can write back. What
 * is saved here is that it was sent, what it said, and what happens next: without
 * the last one the client would be forgotten, so it cannot be left out.
 */
export function AnswerDialog({
  client,
  enquiry,
  onClose,
  onSaved,
}: {
  client: ClientSummary;
  enquiry: ClientEnquiry;
  onClose: () => void;
  onSaved: () => void;
}) {
  const t = useTranslations('workspace.answer');
  const tDraft = useTranslations('workspace.draft');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const { user } = useAuth();
  const [listing, setListing] = useState<Property | null>(null);
  // What the agent typed. Until then the draft is shown, and it may still learn the listing.
  const [typed, setTyped] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const { property_id: propertyId } = enquiry;
  useEffect(() => {
    let here = true;
    if (propertyId) {
      getProperty(propertyId)
        .then((found) => here && setListing(found))
        // The listing is gone. The draft does without it.
        .catch(() => undefined);
    }
    return () => {
      here = false;
    };
  }, [propertyId]);

  const text =
    typed ??
    replyDraft(tDraft, locale, { client: client.name, agent: user?.full_name, listing });

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      // The browser keeps the clipboard to itself. The text is on the page.
    }
  };

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const step = stepOf(new FormData(event.currentTarget));
    setBusy(true);
    setFailed(null);
    try {
      await answerClient(client.id, { ...step, text: text.trim() || null });
      onSaved();
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={t('title', { name: client.name })}
      closeLabel={tCommon('close')}
    >
      <form method="post" onSubmit={submit} className="flex flex-col gap-4">
        <blockquote className="m-0 max-h-40 overflow-y-auto whitespace-pre-wrap break-words border-l-2 border-border pl-3 text-app text-muted-foreground">
          {enquiry.message}
        </blockquote>
        <Field id="answer-text" label={t('text')} hint={t('textHint')}>
          <textarea
            id="answer-text"
            className={cn(FIELD_CLASS, 'h-auto py-2')}
            rows={9}
            maxLength={5000}
            value={text}
            onChange={(event) => {
              setTyped(event.target.value);
              setCopied(false);
            }}
            aria-describedby="answer-text-hint"
            disabled={busy}
          />
        </Field>
        <div className="flex flex-wrap gap-2">
          {client.email ? (
            <Button variant="outline" asChild>
              <a href={letterTo(client.email, tDraft('subject'), text)}>{t('openMail')}</a>
            </Button>
          ) : null}
          <Button type="button" variant="outline" onClick={copy}>
            {copied ? t('copied') : t('copy')}
          </Button>
        </div>
        <StepFields disabled={busy} />
        <FailureNote error={failed} />
        <Button type="submit" disabled={busy} className="self-start">
          {t('save')}
        </Button>
      </form>
    </Modal>
  );
}
