'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Modal } from '@/components/ui/modal';
import { PageHeader, SectionHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { LoadingState } from '@/components/ui/states';
import { useAuth } from '@/contexts/AuthContext';
import { useAgency } from '@/hooks/useAgency';
import { changeAgencyRole, closeAgency, openAgency, removeAgencyMember } from '@/lib/api';
import { isAgent } from '@/lib/roles';
import type { Agency, AgencyMember, AgencyRole } from '@/lib/types';

import { AgencyFailure } from './agency-failure';
import { AgencyLinks } from './agency-links';
import { BecomeAgent } from './become-agent';
import { ColleagueListings } from './colleague-listings';
import { LoadFailure } from './failure';
import { FIELD_CLASS } from './fields';
import { HandOverDialog } from './hand-over-dialog';

const ROLES: AgencyRole[] = ['owner', 'agent', 'viewer'];

/** The agency of the reader: who is in it, who may come in, and what they offer. */
export function AgencyView() {
  const { user } = useAuth();
  const { agency, setAgency, failed, reload } = useAgency();

  if (user && !isAgent(user)) return <BecomeAgent />;
  return (
    <div className={pageShellClass('app', true)}>
      {!agency ? (
        failed ? (
          <LoadFailure error={failed} onRetry={() => void reload()} />
        ) : (
          <LoadingState />
        )
      ) : agency.agency ? (
        <Office seen={agency} name={agency.agency.name} reload={reload} />
      ) : (
        <Alone mayOpen={agency.may_open} onOpened={setAgency} />
      )}
    </div>
  );
}

/** Somebody who works on their own. Whoever runs the installation can open the agency. */
function Alone({ mayOpen, onOpened }: { mayOpen: boolean; onOpened: (agency: Agency) => void }) {
  const t = useTranslations('workspace.agency');
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const open = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get('name') ?? '').trim();
    if (!name) return;
    setBusy(true);
    setFailed(null);
    try {
      onOpened(await openAgency(name));
    } catch (error) {
      setFailed(error);
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title={t('title')} description={t('alone.description')} />
      {mayOpen ? (
        <form method="post" onSubmit={open} className="mt-6 flex max-w-md flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="agency-name">{t('alone.name')}</Label>
            <Input id="agency-name" name="name" maxLength={200} required disabled={busy} />
          </div>
          <AgencyFailure error={failed} />
          <Button type="submit" disabled={busy} className="self-start">
            {t('alone.open')}
          </Button>
        </form>
      ) : (
        <p className="m-0 mt-6 max-w-2xl text-app text-foreground">{t('alone.howToJoin')}</p>
      )}
    </>
  );
}

/** What is asked before it is done: it cannot be taken back with one press. */
interface Question {
  about: 'leave' | 'close' | 'remove';
  name?: string;
  answer: () => Promise<unknown>;
}

function Office({
  seen,
  name,
  reload,
}: {
  seen: Agency;
  name: string;
  reload: () => Promise<void>;
}) {
  const t = useTranslations('workspace.agency');
  const tCommon = useTranslations('common');
  const [question, setQuestion] = useState<Question | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [giver, setGiver] = useState<AgencyMember | null>(null);
  // The listings below change hands with it.
  const [handed, setHanded] = useState(0);

  const owner = seen.my_role === 'owner';
  const me = seen.members.find((member) => member.me);
  // The only owner cannot leave the others without one. They close the agency.
  const mayLeave = !owner || seen.members.some((member) => member.role === 'owner' && !member.me);
  const nameOf = (member: AgencyMember) => member.name || member.email || t('people.noName');

  const change = async (request: () => Promise<unknown>) => {
    setBusy(true);
    setFailed(null);
    setQuestion(null);
    try {
      await request();
    } catch (error) {
      setFailed(error);
    } finally {
      // After a refusal too: the refusal says that this screen is out of date.
      await reload();
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title={<span className="break-words">{name}</span>}
        description={t(`mine.${seen.my_role}`)}
        actions={
          <>
            {me && mayLeave ? (
              <Button
                variant="outline"
                disabled={busy}
                onClick={() =>
                  setQuestion({ about: 'leave', answer: () => removeAgencyMember(me.id) })
                }
              >
                {t('leave.action')}
              </Button>
            ) : null}
            {owner ? (
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => setQuestion({ about: 'close', answer: closeAgency })}
              >
                {t('close.action')}
              </Button>
            ) : null}
          </>
        }
      />
      <div className="mt-3">
        <AgencyFailure error={failed} />
      </div>

      <section className="mt-8 flex flex-col gap-4" aria-label={t('people.title')}>
        <SectionHeader title={t('people.title')} />
        <ul className="m-0 list-none border-t border-foreground p-0">
          {seen.members.map((member) => (
            <li
              key={member.id}
              className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-border py-3"
              data-testid="agency-member"
            >
              <div className="flex min-w-0 flex-col gap-0.5">
                <span className="break-words text-app font-medium text-foreground">
                  {member.me ? t('people.you', { name: nameOf(member) }) : nameOf(member)}
                </span>
                {member.email && member.name ? (
                  <span className="break-all text-label text-muted-foreground">{member.email}</span>
                ) : null}
              </div>
              {owner ? (
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    className={`${FIELD_CLASS} w-auto`}
                    value={member.role}
                    disabled={busy}
                    aria-label={t('people.roleOf', { name: nameOf(member) })}
                    onChange={(event) => {
                      const role = event.target.value as AgencyRole;
                      void change(() => changeAgencyRole(member.id, role));
                    }}
                  >
                    {ROLES.map((role) => (
                      <option key={role} value={role}>
                        {t(`roles.${role}`)}
                      </option>
                    ))}
                  </select>
                  <Button
                    variant="ghost"
                    disabled={busy}
                    aria-label={t('handOver.who', { name: nameOf(member) })}
                    onClick={() => setGiver(member)}
                  >
                    {t('handOver.action')}
                  </Button>
                  {member.me ? null : (
                    <Button
                      variant="ghost"
                      disabled={busy}
                      aria-label={t('people.removeWho', { name: nameOf(member) })}
                      onClick={() =>
                        setQuestion({
                          about: 'remove',
                          name: nameOf(member),
                          answer: () => removeAgencyMember(member.id),
                        })
                      }
                    >
                      {t('people.remove')}
                    </Button>
                  )}
                </div>
              ) : (
                <span className="text-label text-muted-foreground">
                  {t(`roles.${member.role}`)}
                </span>
              )}
            </li>
          ))}
        </ul>
        <p className="m-0 max-w-2xl text-label text-muted-foreground">{t('people.whatIsShared')}</p>
      </section>

      {owner ? <AgencyLinks waiting={seen.invitations} onChange={reload} /> : null}
      <ColleagueListings key={`${seen.members.length}-${handed}`} />

      {giver ? (
        <HandOverDialog
          giver={giver}
          members={seen.members}
          nameOf={nameOf}
          onClose={() => setGiver(null)}
          onHanded={() => setHanded((count) => count + 1)}
        />
      ) : null}

      {question ? (
        <Modal
          open
          onClose={() => setQuestion(null)}
          title={t(`${question.about}.title`, { name: question.name ?? name })}
          description={t(`${question.about}.description`)}
          closeLabel={tCommon('close')}
        >
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => void change(question.answer)}>
              {t(`${question.about}.action`)}
            </Button>
            <Button variant="outline" onClick={() => setQuestion(null)}>
              {tCommon('cancel')}
            </Button>
          </div>
        </Modal>
      ) : null}
    </>
  );
}
