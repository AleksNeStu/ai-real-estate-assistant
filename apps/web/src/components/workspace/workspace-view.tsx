'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Modal } from '@/components/ui/modal';
import { PageHeader, SectionHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { EmptyState, LoadingState } from '@/components/ui/states';
import { useAuth } from '@/contexts/AuthContext';
import { useAgency } from '@/hooks/useAgency';
import { createShortlist, listOwnProperties, listShortlists } from '@/lib/api';
import { isAgent } from '@/lib/roles';
import type {
  AgentProperty,
  AgentPropertyListResponse,
  ListingFilters as Filters,
  ShortlistSummary,
} from '@/lib/types';
import { cn } from '@/lib/utils';

import { BecomeAgent } from './become-agent';
import { ExportDialog } from './export-dialog';
import { FailureNote, LoadFailure } from './failure';
import { ImportDialog } from './import-dialog';
import { ListingDialog } from './listing-dialog';
import { ListingFilters } from './listing-filters';
import { ListingBrief, useListingWords } from './listing-line';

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
  const [filters, setFilters] = useState<Filters>({});
  const [failed, setFailed] = useState<unknown>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  // The listing in the form. `new` is one that is not written yet.
  const [editing, setEditing] = useState<AgentProperty | 'new' | null>(null);
  const [open, setOpen] = useState<'import' | 'export' | 'name' | null>(null);
  // The shortlists count their listings, so they are read again when one is deleted.
  const [deleted, setDeleted] = useState(0);

  const load = useCallback(async (asked: Filters, after: AgentProperty[] = []) => {
    try {
      const page = await listOwnProperties(asked, after.length);
      setListed({ ...page, items: [...after, ...page.items] });
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  useEffect(() => {
    void load({});
  }, [load]);

  const toggle = (id: string) =>
    setChosen((now) => (now.includes(id) ? now.filter((other) => other !== id) : [...now, id]));

  const search = (asked: Filters) => {
    setFilters(asked);
    void load(asked);
  };

  const keep = (saved: AgentProperty) => {
    if (listed?.items.some((item) => item.id === saved.id)) {
      const items = listed.items.map((item) => (item.id === saved.id ? saved : item));
      setListed({ ...listed, items });
    } else {
      void load(filters);
    }
  };

  const forget = (id: string) => {
    setChosen((now) => now.filter((other) => other !== id));
    setDeleted((count) => count + 1);
    void load(filters);
  };

  // No city, no listing: whatever is searched for, there is nothing yet.
  const empty = listed?.cities.length === 0;
  const actions = looksOn ? (
    empty ? undefined : (
      <Button variant="outline" onClick={() => setOpen('export')}>
        {t('export.open')}
      </Button>
    )
  ) : (
    <>
      {empty ? <Button onClick={() => setOpen('import')}>{t('import.open')}</Button> : null}
      <Button variant="outline" onClick={() => setEditing('new')}>
        {t('listings.add')}
      </Button>
      {empty ? null : (
        <>
          <Button variant="outline" onClick={() => setOpen('import')}>
            {t('import.open')}
          </Button>
          <Button variant="outline" onClick={() => setOpen('export')}>
            {t('export.open')}
          </Button>
        </>
      )}
    </>
  );

  return (
    <div className={pageShellClass('app', true)}>
      <PageHeader title={t('title')} description={t('description')} />

      <section className="mt-8 flex flex-col gap-4" aria-label={t('listings.title')}>
        <SectionHeader title={t('listings.title')} actions={empty ? undefined : actions} />
        {looksOn ? (
          <p className="m-0 text-app text-muted-foreground" role="status">
            {t('listings.looksOn')}
          </p>
        ) : null}
        {failed && !listed ? (
          <LoadFailure error={failed} onRetry={() => void load(filters)} />
        ) : !listed ? (
          <LoadingState />
        ) : empty ? (
          <EmptyState
            title={t('listings.empty')}
            description={t('listings.emptyHint')}
            steps={t.raw('listings.steps') as string[]}
            action={actions ? <div className="flex flex-wrap gap-2">{actions}</div> : undefined}
          />
        ) : (
          <>
            <ListingFilters id="own" cities={listed.cities} onSearch={search} />
            <FailureNote error={failed} />
            <p className="m-0 text-label text-muted-foreground" role="status">
              {listed.total
                ? t('listings.found', { count: listed.total })
                : t('listings.nothingFound')}
            </p>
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
                    <ListingBrief
                      listing={property}
                      name={
                        looksOn ? undefined : (
                          <label htmlFor={`pick-${property.id}`}>{words.title(property)}</label>
                        )
                      }
                    />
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
            ) : null}
            {listed.items.length < listed.total ? (
              <Button
                variant="outline"
                className="self-start"
                onClick={() => void load(filters, listed.items)}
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
            <Button onClick={() => setOpen('name')}>{t('shortlists.create')}</Button>
          </div>
        ) : null}
      </section>

      <Shortlists key={deleted} />

      <ImportDialog
        open={open === 'import'}
        onClose={() => setOpen(null)}
        onImported={() => void load(filters)}
      />
      {open === 'export' ? <ExportDialog onClose={() => setOpen(null)} /> : null}
      {open === 'name' ? <NameDialog propertyIds={chosen} onClose={() => setOpen(null)} /> : null}
      {editing ? (
        <ListingDialog
          listing={editing === 'new' ? undefined : editing}
          onClose={() => setEditing(null)}
          onSaved={keep}
          onDeleted={forget}
        />
      ) : null}
    </div>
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
      <form method="post" onSubmit={submit} className="flex flex-col gap-4">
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
      {failed ? <LoadFailure error={failed} onRetry={() => void load()} /> : null}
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
