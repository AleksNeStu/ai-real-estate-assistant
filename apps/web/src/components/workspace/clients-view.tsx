'use client';

import { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { PageHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { EmptyState, LoadingState } from '@/components/ui/states';
import { useAuth } from '@/contexts/AuthContext';
import { useAgency } from '@/hooks/useAgency';
import { Link } from '@/i18n/navigation';
import { listClients } from '@/lib/api';
import { dayInWords, localDay } from '@/lib/day';
import { isAgent } from '@/lib/roles';
import type { ClientListResponse, ClientStatus, ClientSummary } from '@/lib/types';

import { BecomeAgent } from './become-agent';
import { ClientDialog } from './client-dialog';
import { FailureNote, LoadFailure } from './failure';
import { Choice, Field } from './fields';

/** Everybody the agent works for. The next step decides the order. */
export function ClientsView() {
  const { user } = useAuth();
  if (user && !isAgent(user)) return <BecomeAgent />;
  return <Clients />;
}

interface Asked {
  q: string;
  status: ClientStatus | '';
}

const EVERYBODY: Asked = { q: '', status: '' };

function Clients() {
  const t = useTranslations('workspace.clients');
  const locale = useLocale();
  const router = useRouter();
  const { looksOn } = useAgency();
  const [asked, setAsked] = useState<Asked>(EVERYBODY);
  const [found, setFound] = useState<ClientListResponse | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [adding, setAdding] = useState(false);

  const load = useCallback(async ({ q, status }: Asked, after: ClientSummary[] = []) => {
    try {
      const page = await listClients(q, status, after.length);
      setFound({ ...page, items: [...after, ...page.items] });
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  useEffect(() => {
    void load(EVERYBODY);
  }, [load]);

  const search = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const next: Asked = {
      q: String(form.get('q') ?? '').trim(),
      status: String(form.get('status') ?? '') as Asked['status'],
    };
    setAsked(next);
    void load(next);
  };

  const nobody = found?.total === 0 && !asked.q && !asked.status;
  const add = looksOn ? undefined : (
    <Button onClick={() => setAdding(true)}>{t('add')}</Button>
  );

  return (
    <div className={pageShellClass('app', true)}>
      <PageHeader
        title={t('title')}
        description={t('description')}
        actions={nobody ? undefined : add}
      />
      <div className="mt-6 flex flex-col gap-4">
        {failed && !found ? (
          <LoadFailure error={failed} onRetry={() => void load(asked)} />
        ) : !found ? (
          <LoadingState />
        ) : nobody ? (
          <EmptyState title={t('empty')} description={t('emptyHint')} action={add} />
        ) : (
          <>
            <form
              method="post"
              role="search"
              onSubmit={search}
              className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto]"
            >
              <Field id="clients-q" label={t('search')}>
                <Input id="clients-q" name="q" type="search" maxLength={200} />
              </Field>
              <Field id="clients-status" label={t('fields.status')}>
                <Choice
                  id="clients-status"
                  name="status"
                  none={t('everybody')}
                  options={(['open', 'won', 'lost'] as const).map(
                    (status) => [status, t(`status.${status}`)] as const
                  )}
                />
              </Field>
              <Button type="submit" variant="outline" className="justify-self-start">
                {t('find')}
              </Button>
            </form>
            <FailureNote error={failed} />
            <p className="m-0 text-label text-muted-foreground" role="status">
              {found.total ? t('found', { count: found.total }) : t('nobodyFound')}
            </p>
            <ul className="m-0 list-none border-t border-foreground p-0 empty:hidden">
              {found.items.map((client) => (
                <li key={client.id} className="border-b border-border" data-testid="client">
                  <Link
                    href={`/workspace/clients/${client.id}`}
                    className="flex flex-col gap-0.5 py-3 hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-ring"
                  >
                    <span className="break-words text-app font-medium text-foreground">
                      {client.name}
                    </span>
                    <Step client={client} locale={locale} />
                  </Link>
                </li>
              ))}
            </ul>
            {found.items.length < found.total ? (
              <Button
                variant="outline"
                className="self-start"
                onClick={() => void load(asked, found.items)}
              >
                {t('more', { count: found.total - found.items.length })}
              </Button>
            ) : null}
          </>
        )}
      </div>
      {adding ? (
        <ClientDialog
          onClose={() => setAdding(false)}
          onSaved={(client) => router.push(`/${locale}/workspace/clients/${client.id}`)}
        />
      ) : null}
    </div>
  );
}

/** What is planned with a client and for which day, or how it ended. */
export function Step({ client, locale }: { client: ClientSummary; locale: string }) {
  const t = useTranslations('workspace.clients');
  if (client.status !== 'open' || !client.next_on) {
    return (
      <span className="text-label text-muted-foreground">{t(`status.${client.status}`)}</span>
    );
  }
  const due = client.next_on <= localDay();
  return (
    <span className="flex flex-col gap-0.5 text-label">
      <span className={due ? 'text-warning' : 'text-muted-foreground'}>
        {dayInWords(client.next_on, locale)}
      </span>
      <span className="break-words text-foreground">{client.next_step ?? t('undecided')}</span>
    </span>
  );
}
