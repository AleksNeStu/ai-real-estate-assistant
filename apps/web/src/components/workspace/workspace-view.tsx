'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Modal } from '@/components/ui/modal';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader, SectionHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { EmptyState, LoadingState } from '@/components/ui/states';
import { useAuth } from '@/contexts/AuthContext';
import { useAgency } from '@/hooks/useAgency';
import { createShortlist, listOwnProperties, listShortlists } from '@/lib/api';
import { isAgent } from '@/lib/roles';
import type { AgentProperty, AgentPropertyListResponse, ShortlistSummary } from '@/lib/types';
import { cn } from '@/lib/utils';

import { BecomeAgent } from './become-agent';
import { EditDialog } from './edit-dialog';
import { FailureNote, LoadFailure } from './failure';
import { ImportDialog } from './import-dialog';
import { useListingWords } from './listing-line';
import { ListingSearch } from './listing-search';

/** Where an agent works: their own properties, and the shortlists made of them. */
export function WorkspaceView() {
  const { user } = useAuth();
  if (user && !isAgent(user)) return <BecomeAgent />;
  return <Desk />;
}

function Desk() {
  const t = useTranslations('workspace');
  const tCommon = useTranslations('common');
  const words = useListingWords();
  const { looksOn } = useAgency();

  const [listed, setListed] = useState<AgentPropertyListResponse | null>(null);
  const [query, setQuery] = useState('');
  const [failed, setFailed] = useState<unknown>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  const [editing, setEditing] = useState<AgentProperty | null>(null);
  const [importing, setImporting] = useState(false);
  const [naming, setNaming] = useState(false);

  const load = useCallback(async (search: string, after: AgentProperty[] = []) => {
    try {
      const page = await listOwnProperties(search, after.length);
      setListed({ items: [...after, ...page.items], total: page.total });
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  useEffect(() => {
    void load('');
  }, [load]);

  const toggle = (id: string) =>
    setChosen((now) => (now.includes(id) ? now.filter((other) => other !== id) : [...now, id]));

  const search = (typed: string) => {
    setQuery(typed);
    void load(typed);
  };

  const empty = listed?.total === 0 && !query;
  const importButton = looksOn ? undefined : (
    <Button variant={empty ? 'default' : 'outline'} onClick={() => setImporting(true)}>
      {t('import.open')}
    </Button>
  );

  return (
    <div className={pageShellClass('app', true)}>
      <PageHeader title={t('title')} description={t('description')} />

      <section className="mt-8 flex flex-col gap-4" aria-label={t('listings.title')}>
        <SectionHeader title={t('listings.title')} actions={empty ? undefined : importButton} />
        {looksOn ? (
          <p className="m-0 text-app text-muted-foreground" role="status">
            {t('listings.looksOn')}
          </p>
        ) : null}
        {failed && !listed ? (
          <LoadFailure error={failed} onRetry={() => void load(query)} />
        ) : !listed ? (
          <LoadingState />
        ) : empty ? (
          <EmptyState
            title={t('listings.empty')}
            description={t('listings.emptyHint')}
            steps={t.raw('listings.steps') as string[]}
            action={importButton}
          />
        ) : (
          <>
            <ListingSearch id="listing-search" onSearch={search} />
            <FailureNote error={failed} />
            {listed.items.length ? (
              <ul className="m-0 list-none border-t border-foreground p-0">
                {listed.items.map((property) => (
                  <li
                    key={property.id}
                    className={cn(
                      'grid items-start gap-3 border-b border-border py-3',
                      !looksOn && 'grid-cols-[auto_minmax(0,1fr)_auto]'
                    )}
                    data-testid="own-listing"
                  >
                    {looksOn ? null : (
                      <input
                        type="checkbox"
                        id={`pick-${property.id}`}
                        checked={chosen.includes(property.id)}
                        onChange={() => toggle(property.id)}
                        className="mt-0.5 size-6 shrink-0 accent-[hsl(var(--action))]"
                      />
                    )}
                    <div className="flex min-w-0 flex-col gap-0.5">
                      <ListingName
                        htmlFor={looksOn ? undefined : `pick-${property.id}`}
                        className="break-words text-app font-medium text-foreground"
                      >
                        {words.title(property)}
                      </ListingName>
                      <span className="font-mono text-app text-foreground">
                        {words.price(property)}
                      </span>
                      <span className="break-words text-label text-muted-foreground">
                        {[words.place(property), words.facts(property)].filter(Boolean).join(' · ')}
                      </span>
                      {property.reference ? (
                        <MonoAnnotation className="break-words">{property.reference}</MonoAnnotation>
                      ) : null}
                    </div>
                    {looksOn ? null : (
                      <Button
                        variant="ghost"
                        onClick={() => setEditing(property)}
                        aria-label={`${tCommon('edit')}: ${words.title(property)}`}
                      >
                        {tCommon('edit')}
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="m-0 text-app text-muted-foreground" role="status">
                {t('listings.nothingFound')}
              </p>
            )}
            {listed.items.length < listed.total ? (
              <Button
                variant="outline"
                className="self-start"
                onClick={() => void load(query, listed.items)}
              >
                {t('listings.more', { count: listed.total - listed.items.length })}
              </Button>
            ) : null}
          </>
        )}
        {chosen.length && !looksOn ? (
          <div className="sticky bottom-0 flex flex-wrap items-center justify-between gap-3 border-t border-foreground bg-background py-3">
            <span className="text-app text-foreground" role="status">
              {t('shortlists.chosen', { count: chosen.length })}
            </span>
            <Button onClick={() => setNaming(true)}>{t('shortlists.create')}</Button>
          </div>
        ) : null}
      </section>

      <Shortlists />

      <ImportDialog
        open={importing}
        onClose={() => setImporting(false)}
        onImported={() => void load(query)}
      />
      {editing ? (
        <EditDialog
          property={editing}
          onClose={() => setEditing(null)}
          onSaved={(saved) => {
            setEditing(null);
            setListed(
              (now) =>
                now && {
                  ...now,
                  items: now.items.map((item) => (item.id === saved.id ? saved : item)),
                }
            );
          }}
        />
      ) : null}
      {naming ? <NameDialog propertyIds={chosen} onClose={() => setNaming(false)} /> : null}
    </div>
  );
}

/** The name of a listing. Where the listing can be picked, it names the box. */
function ListingName({ htmlFor, className, children }: React.ComponentProps<'label'>) {
  if (!htmlFor) return <span className={className}>{children}</span>;
  return (
    <label htmlFor={htmlFor} className={className}>
      {children}
    </label>
  );
}

function NameDialog({ propertyIds, onClose }: { propertyIds: string[]; onClose: () => void }) {
  const t = useTranslations('workspace.shortlists');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const router = useRouter();
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get('name') ?? '').trim();
    if (!name) return;
    setBusy(true);
    setFailed(null);
    try {
      const shortlist = await createShortlist({ name, property_ids: propertyIds });
      router.push(`/${locale}/workspace/shortlists/${shortlist.id}`);
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={t('create')} closeLabel={tCommon('close')}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="shortlist-name">{t('name')}</Label>
          <Input
            id="shortlist-name"
            name="name"
            maxLength={200}
            required
            disabled={busy}
            aria-describedby="shortlist-name-hint"
          />
          <p id="shortlist-name-hint" className="m-0 text-label text-muted-foreground">
            {t('nameHint')}
          </p>
        </div>
        <FailureNote error={failed} />
        <Button type="submit" disabled={busy} className="self-start">
          {tCommon('create')}
        </Button>
      </form>
    </Modal>
  );
}

/** The shortlists sent so far, each with what the client said. */
function Shortlists() {
  const t = useTranslations('workspace.shortlists');
  const locale = useLocale();
  const [items, setItems] = useState<ShortlistSummary[]>([]);
  const [failed, setFailed] = useState<unknown>(null);

  const load = useCallback(async () => {
    try {
      setItems((await listShortlists()).items);
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (!items.length && !failed) return null;
  return (
    <section className="mt-12 flex flex-col gap-4" aria-label={t('title')}>
      <SectionHeader title={t('title')} />
      {failed ? (
        <LoadFailure error={failed} onRetry={() => void load()} />
      ) : null}
      <ul className={items.length ? 'm-0 list-none border-t border-foreground p-0' : 'hidden'}>
        {items.map((shortlist) => (
          <li key={shortlist.id} className="border-b border-border">
            <Link
              href={`/${locale}/workspace/shortlists/${shortlist.id}`}
              className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-3 hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-ring"
            >
              <span className="min-w-0 break-words text-app font-medium text-foreground">
                {shortlist.name}
              </span>
              <span className="text-label text-muted-foreground">
                {[
                  t('size', { count: shortlist.property_count }),
                  t('liked', { count: shortlist.liked_count }),
                  shortlist.shared ? t('linkOn') : t('linkOff'),
                ].join(' · ')}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
