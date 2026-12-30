'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { PageHeader, SectionHeader } from '@/components/ui/page-header';
import { pageShellClass } from '@/components/ui/page-shell';
import { LoadingState } from '@/components/ui/states';
import { useAuth } from '@/contexts/AuthContext';
import { useAgency } from '@/hooks/useAgency';
import { Link } from '@/i18n/navigation';
import { ApiError, createValuation, listValuations } from '@/lib/api';
import { dayInWords } from '@/lib/day';
import { flatAddress } from '@/lib/flat-address';
import { formatPrice, resolveLocale } from '@/lib/format';
import { isAgent } from '@/lib/roles';
import type {
  DeedMarket,
  DeedValuationListResponse,
  DeedValuationSummary,
  TownChoice,
} from '@/lib/types';

import { BecomeAgent } from './become-agent';
import { BrandDialog } from './brand-dialog';
import { FailureNote, LoadFailure } from './failure';
import { Choice, Field } from './fields';

const MARKETS: DeedMarket[] = ['secondary', 'primary', 'any'];

/** The towns to choose from, when the name alone does not say which one it is. */
function townsIn(error: unknown): TownChoice[] | null {
  if (!(error instanceof ApiError) || error.code !== 'which_town') return null;
  return (error.detail as { towns?: TownChoice[] }).towns ?? null;
}

/** Value a flat from registered sales, and find the reports made before. */
export function ValuationsView() {
  const { user } = useAuth();
  if (user && !isAgent(user)) return <BecomeAgent />;
  return <Valuations />;
}

function Valuations() {
  const t = useTranslations('workspace.valuations');
  const { looksOn } = useAgency();
  const [branding, setBranding] = useState(false);

  return (
    <div className={pageShellClass('app', true)}>
      <PageHeader
        title={t('title')}
        description={t('description')}
        actions={
          looksOn ? undefined : (
            <Button variant="outline" onClick={() => setBranding(true)}>
              {t('brand.open')}
            </Button>
          )
        }
      />
      {looksOn ? null : <NewValuation />}
      <Made />
      {branding ? <BrandDialog onClose={() => setBranding(false)} /> : null}
    </div>
  );
}

function NewValuation() {
  const t = useTranslations('workspace.valuations');
  const tFields = useTranslations('workspace.fields');
  const locale = useLocale();
  const router = useRouter();
  const [failed, setFailed] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [asked, setAsked] = useState<{ city: string; towns: TownChoice[] } | null>(null);
  const choice = useRef<HTMLSelectElement>(null);

  // The question is what the form waits for now.
  useEffect(() => {
    if (asked) choice.current?.focus();
  }, [asked]);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const said = (name: string) => String(form.get(name) ?? '').trim();
    setBusy(true);
    setFailed(null);
    try {
      const made = await createValuation({
        city: said('city'),
        street: said('street'),
        number: said('number'),
        area_sqm: Number(said('area_sqm')),
        market: said('market') as DeedMarket,
        ...(said('county') ? { county: said('county') } : {}),
      });
      router.push(`/${locale}/workspace/valuations/${made.id}`);
    } catch (error) {
      const towns = townsIn(error);
      if (towns) setAsked({ city: said('city'), towns });
      else setFailed(error);
      setBusy(false);
    }
  };

  return (
    <form
      method="post"
      onSubmit={submit}
      className="mt-6 flex flex-col gap-4 border-y border-border py-5"
      aria-label={t('new')}
    >
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_7rem_8rem_1fr]">
        <Field id="valued-city" label={tFields('city')}>
          <Input
            id="valued-city"
            name="city"
            minLength={2}
            maxLength={120}
            required
            disabled={busy}
            onChange={() => setAsked(null)}
          />
        </Field>
        <Field id="valued-street" label={t('street')}>
          <Input id="valued-street" name="street" maxLength={120} disabled={busy} />
        </Field>
        <Field id="valued-number" label={t('number')}>
          <Input id="valued-number" name="number" maxLength={16} disabled={busy} />
        </Field>
        <Field id="valued-area" label={tFields('area_sqm')}>
          <Input
            id="valued-area"
            name="area_sqm"
            type="number"
            inputMode="decimal"
            min={10}
            max={500}
            step="any"
            required
            disabled={busy}
          />
        </Field>
        <Field id="valued-market" label={t('market')}>
          <Choice
            id="valued-market"
            name="market"
            options={MARKETS.map((market) => [market, t(`markets.${market}`)] as const)}
            disabled={busy}
          />
        </Field>
      </div>
      <p className="m-0 text-label text-muted-foreground">{t('streetHint')}</p>
      {asked ? (
        <Field
          id="valued-county"
          label={t('whichTown', { city: asked.city })}
          hint={t('whichTownHint')}
          className="max-w-md"
        >
          <Choice
            id="valued-county"
            name="county"
            aria-describedby="valued-county-hint"
            none={t('chooseTown')}
            options={asked.towns.map(
              (town) =>
                [
                  town.county,
                  t(town.county_name ? 'townOption' : 'townOptionCity', {
                    county: town.county_name ?? '',
                    voivodeship: town.voivodeship,
                    count: town.sales,
                  }),
                ] as const
            )}
            defaultValue=""
            required
            ref={choice}
            disabled={busy}
          />
        </Field>
      ) : null}
      <FailureNote error={failed} />
      <Button type="submit" disabled={busy} className="self-start">
        {busy ? t('counting') : t('count')}
      </Button>
    </form>
  );
}

function Made() {
  const t = useTranslations('workspace.valuations');
  const locale = useLocale();
  const [made, setMade] = useState<DeedValuationListResponse | null>(null);
  const [failed, setFailed] = useState<unknown>(null);
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 2 });

  const load = useCallback(async (after: DeedValuationSummary[] = []) => {
    try {
      const page = await listValuations(after.length);
      setMade({ ...page, items: [...after, ...page.items] });
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (!made) {
    return (
      <div className="mt-10">
        {failed ? <LoadFailure error={failed} onRetry={() => void load()} /> : <LoadingState />}
      </div>
    );
  }
  if (!made.total) return <p className="m-0 mt-8 text-app text-muted-foreground">{t('empty')}</p>;
  return (
    <section className="mt-10 flex flex-col gap-3" aria-label={t('made')}>
      <SectionHeader title={t('made')} />
      <ul className="m-0 list-none border-t border-foreground p-0">
        {made.items.map((one) => (
          <li key={one.id} className="border-b border-border" data-testid="valuation">
            <Link
              href={`/workspace/valuations/${one.id}`}
              className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-3 hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-ring"
            >
              <span className="flex min-w-0 flex-col gap-0.5">
                <span className="break-words text-app font-medium text-foreground">
                  {flatAddress(one)}
                </span>
                <span className="text-label text-muted-foreground">
                  {[
                    `${number.format(one.area_sqm)} m²`,
                    dayInWords(one.valued_on, locale, 'long'),
                    one.shared ? t('linkOn') : null,
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </span>
              </span>
              <span className="font-mono text-app text-foreground">
                {one.estimate ? formatPrice(one.estimate, 'PLN', locale) : t('noNumber')}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <FailureNote error={failed} />
      {made.items.length < made.total ? (
        <Button variant="outline" className="self-start" onClick={() => void load(made.items)}>
          {t('more', { count: made.total - made.items.length })}
        </Button>
      ) : null}
    </section>
  );
}
