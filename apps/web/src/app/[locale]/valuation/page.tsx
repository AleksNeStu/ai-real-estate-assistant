'use client';

import React, { useId, useMemo, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { Loader2, Scale, TrendingUp } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { EmptyState, ErrorState } from '@/components/ui/states';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { PageHeader } from '@/components/ui/page-header';
import { ForecastChart } from '@/components/valuation/forecast-chart';
import { ForecastLedger } from '@/components/valuation/forecast-ledger';
import { RegisterValuation } from '@/components/valuation/register-valuation';
import { ValuationShare } from '@/components/valuation/valuation-share';
import { priceForecastApi, valuationApi } from '@/lib/api';
import type { PriceForecastResponse, ValuationResponse } from '@/lib/api/tools';
import { DEFAULT_CURRENCY, formatPrice, priceCurrency } from '@/lib/format';
import { absoluteUrl } from '@/lib/site';
import { encodeValuationSlug } from '@/lib/valuation-slug';

type FeatureForm = {
  city: string;
  neighborhood: string;
  property_type: string;
  area_sqm: string;
  rooms: string;
  year_built: string;
  price: string;
  currency: string;
};

const DEFAULT_FORM: FeatureForm = {
  city: '',
  neighborhood: '',
  property_type: 'apartment',
  area_sqm: '',
  rooms: '',
  year_built: '',
  price: '',
  currency: DEFAULT_CURRENCY,
};

const HORIZON_OPTIONS = [1, 3, 5, 10];

/** The address the reader names: the city and the street the register knows. */
type AddressForm = {
  city: string;
  street: string;
  area_sqm: string;
  rooms: string;
};

const DEFAULT_ADDRESS: AddressForm = {
  city: '',
  street: '',
  area_sqm: '',
  rooms: '',
};

/** How the reader names the property: the catalogue's own id, its facts, or its address. */
type ValuationMode = 'id' | 'features' | 'address';

export default function ValuationPage() {
  const t = useTranslations('pages.valuation');
  const locale = useLocale();
  const params = useSearchParams();
  const initialPropertyId = params?.get('property_id') ?? '';

  const [mode, setMode] = useState<ValuationMode>(initialPropertyId ? 'id' : 'features');
  const [propertyId, setPropertyId] = useState<string>(initialPropertyId);
  const [form, setForm] = useState<FeatureForm>(DEFAULT_FORM);
  const [address, setAddress] = useState<AddressForm>(DEFAULT_ADDRESS);
  const [horizons, setHorizons] = useState<number[]>([1, 3, 5]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PriceForecastResponse | null>(null);
  const [registerResult, setRegisterResult] = useState<ValuationResponse | null>(null);

  const features = useMemo(() => {
    if (mode !== 'features') return null;
    const out: Record<string, unknown> = {};
    if (form.city.trim()) out.city = form.city.trim();
    if (form.neighborhood.trim()) out.neighborhood = form.neighborhood.trim();
    if (form.property_type.trim()) out.property_type = form.property_type.trim();
    if (form.area_sqm.trim()) {
      const v = Number(form.area_sqm);
      if (Number.isFinite(v) && v > 0) out.area_sqm = v;
    }
    if (form.rooms.trim()) {
      const v = Number(form.rooms);
      if (Number.isFinite(v) && v > 0) out.rooms = v;
    }
    if (form.year_built.trim()) {
      const v = Number(form.year_built);
      if (Number.isFinite(v) && v > 1500 && v < 2100) out.year_built = v;
    }
    if (form.price.trim()) {
      const v = Number(form.price);
      if (Number.isFinite(v) && v > 0) out.price = v;
    }
    if (form.currency.trim()) out.currency = form.currency.trim().toUpperCase();
    return Object.keys(out).length ? out : null;
  }, [form, mode]);

  const canSubmit =
    mode === 'id'
      ? propertyId.trim().length > 0
      : mode === 'features'
        ? features !== null
        : address.city.trim().length > 0 && address.street.trim().length > 0;

  /**
   * The link to this answer.
   *
   * The address the reader typed names the place, and the place names the
   * link - so the same address always produces the same link, and the answer
   * can be sent to somebody instead of dying with the tab.
   */
  const shareUrl = useMemo(() => {
    if (!registerResult) return null;
    const area = Number(address.area_sqm);
    const rooms = Number(address.rooms);
    const slug = encodeValuationSlug({
      city: address.city.trim(),
      street: address.street.trim(),
      area_sqm: Number.isFinite(area) && area > 0 ? area : undefined,
      rooms: Number.isFinite(rooms) && rooms > 0 ? rooms : undefined,
    });
    return slug ? absoluteUrl(`/${locale}/valuation/${slug}`) : null;
  }, [address, registerResult, locale]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setResult(null);
    setRegisterResult(null);
    if (!canSubmit) {
      setError(
        mode === 'features'
          ? t('errors.requiredFields')
          : mode === 'address'
            ? t('errors.addressRequired')
            : t('errors.propertyId')
      );
      return;
    }
    setLoading(true);
    try {
      if (mode === 'address') {
        const area = Number(address.area_sqm);
        const rooms = Number(address.rooms);
        const res = await valuationApi({
          city: address.city.trim(),
          street: address.street.trim(),
          area_sqm: Number.isFinite(area) && area > 0 ? area : undefined,
          rooms: Number.isFinite(rooms) && rooms > 0 ? rooms : undefined,
        });
        setRegisterResult(res);
      } else {
        const res = await priceForecastApi({
          property_id: mode === 'id' ? propertyId.trim() : undefined,
          property_features: mode === 'features' ? (features ?? undefined) : undefined,
          horizon_years: horizons,
        });
        setResult(res);
      }
    } catch (err: unknown) {
      const msg =
        err && typeof err === 'object' && 'message' in err
          ? String((err as { message: unknown }).message)
          : mode === 'address'
            ? t('errors.valuationFailed')
            : t('errors.forecastFailed');
      setError(msg);
    } finally {
      setLoading(false);
    }
  }

  const toggleHorizon = (years: number) => {
    setHorizons((prev) =>
      prev.includes(years)
        ? prev.filter((h) => h !== years)
        : [...prev, years].sort((a, b) => a - b)
    );
  };

  /**
   * Switching the way the property is named clears the answer: the forecast
   * of one property is not the answer to a question about another.
   */
  const switchMode = (next: ValuationMode) => {
    setMode(next);
    setResult(null);
    setRegisterResult(null);
    setError(null);
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-var(--topbar-h))] w-full max-w-page flex-col">
      <div className="border-b border-border px-6 pb-5 pt-6">
        <PageHeader
          title={t('title')}
          description={t('description')}
          actions={
            <MonoAnnotation>
              {mode === 'address' ? t('registerSource') : t('source')}
            </MonoAnnotation>
          }
        />
      </div>

      <div className="grid flex-1 gap-6 px-6 py-6 lg:grid-cols-[380px_minmax(0,1fr)]">
        <form
          onSubmit={handleSubmit}
          className="flex flex-col gap-4 border-b border-border pb-6 lg:border-b-0 lg:border-r lg:pb-0 lg:pr-6"
          data-testid="valuation-form"
        >
          <div className="grid grid-cols-3 overflow-hidden rounded-md border border-border">
            <button
              type="button"
              onClick={() => switchMode('id')}
              aria-pressed={mode === 'id'}
              className={[
                'h-9 px-1 text-label font-medium transition-colors focus-visible:outline-none focus-visible:outline-2 focus-visible:outline-ring/50',
                mode === 'id'
                  ? 'bg-foreground text-background'
                  : 'bg-background text-foreground hover:bg-muted',
              ].join(' ')}
            >
              {t('mode.byId')}
            </button>
            <button
              type="button"
              onClick={() => switchMode('features')}
              aria-pressed={mode === 'features'}
              className={[
                'h-9 px-1 text-label font-medium transition-colors focus-visible:outline-none focus-visible:outline-2 focus-visible:outline-ring/50',
                mode === 'features'
                  ? 'bg-foreground text-background'
                  : 'bg-background text-foreground hover:bg-muted',
              ].join(' ')}
            >
              {t('mode.byFeatures')}
            </button>
            <button
              type="button"
              onClick={() => switchMode('address')}
              aria-pressed={mode === 'address'}
              data-testid="valuation-mode-address"
              className={[
                'h-9 px-1 text-label font-medium transition-colors focus-visible:outline-none focus-visible:outline-2 focus-visible:outline-ring/50',
                mode === 'address'
                  ? 'bg-foreground text-background'
                  : 'bg-background text-foreground hover:bg-muted',
              ].join(' ')}
            >
              {t('mode.byAddress')}
            </button>
          </div>

          {mode === 'id' ? (
            <div className="flex flex-col gap-1.5">
              <label htmlFor="property_id" className="text-annot font-medium text-foreground">
                {t('form.propertyId')}
              </label>
              <input
                id="property_id"
                type="text"
                placeholder={t('propertyIdPlaceholder')}
                className="h-9 rounded-md border border-input bg-background px-2.5 font-mono text-label text-foreground outline-none focus-visible:outline-2 focus-visible:outline-ring/50"
                value={propertyId}
                onChange={(e) => setPropertyId(e.target.value)}
                disabled={loading}
              />
              <span className="text-annot text-muted-foreground">{t('form.propertyIdHint')}</span>
            </div>
          ) : mode === 'address' ? (
            <div className="flex flex-col gap-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Field
                  label={t('form.city')}
                  value={address.city}
                  onChange={(v) => setAddress((a) => ({ ...a, city: v }))}
                  disabled={loading}
                  placeholder={t('form.cityPlaceholder')}
                />
                <Field
                  label={t('form.street')}
                  value={address.street}
                  onChange={(v) => setAddress((a) => ({ ...a, street: v }))}
                  disabled={loading}
                  placeholder={t('form.streetPlaceholder')}
                />
                <Field
                  label={t('form.area')}
                  value={address.area_sqm}
                  onChange={(v) => setAddress((a) => ({ ...a, area_sqm: v }))}
                  disabled={loading}
                  inputMode="decimal"
                />
                <Field
                  label={t('form.rooms')}
                  value={address.rooms}
                  onChange={(v) => setAddress((a) => ({ ...a, rooms: v }))}
                  disabled={loading}
                  inputMode="decimal"
                />
              </div>
              <span className="text-annot text-muted-foreground">{t('form.registerHint')}</span>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Field
                label={t('form.city')}
                value={form.city}
                onChange={(v) => setForm((f) => ({ ...f, city: v }))}
                disabled={loading}
              />
              <Field
                label={t('form.neighborhood')}
                value={form.neighborhood}
                onChange={(v) => setForm((f) => ({ ...f, neighborhood: v }))}
                disabled={loading}
              />
              <Field
                label={t('form.type')}
                value={form.property_type}
                onChange={(v) => setForm((f) => ({ ...f, property_type: v }))}
                disabled={loading}
                placeholder={t('form.typePlaceholder')}
              />
              <Field
                label={t('form.area')}
                value={form.area_sqm}
                onChange={(v) => setForm((f) => ({ ...f, area_sqm: v }))}
                disabled={loading}
                inputMode="decimal"
              />
              <Field
                label={t('form.rooms')}
                value={form.rooms}
                onChange={(v) => setForm((f) => ({ ...f, rooms: v }))}
                disabled={loading}
                inputMode="decimal"
              />
              <Field
                label={t('form.yearBuilt')}
                value={form.year_built}
                onChange={(v) => setForm((f) => ({ ...f, year_built: v }))}
                disabled={loading}
                inputMode="numeric"
              />
              <Field
                label={t('form.askingPrice')}
                value={form.price}
                onChange={(v) => setForm((f) => ({ ...f, price: v }))}
                disabled={loading}
                inputMode="decimal"
              />
              <Field
                label={t('form.currency')}
                value={form.currency}
                onChange={(v) => setForm((f) => ({ ...f, currency: v }))}
                disabled={loading}
                placeholder={t('form.currencyPlaceholder')}
              />
            </div>
          )}

          {mode === 'address' ? null : (
            <div className="flex flex-col gap-1.5">
              <span className="text-annot font-medium text-foreground">{t('horizons.title')}</span>
              <div className="flex flex-wrap gap-1.5">
                {HORIZON_OPTIONS.map((years) => {
                  const active = horizons.includes(years);
                  return (
                    <button
                      key={years}
                      type="button"
                      aria-pressed={active}
                      onClick={() => toggleHorizon(years)}
                      disabled={loading}
                      className={[
                        'h-8 flex-1 rounded-md border px-2 font-mono text-label font-medium transition-colors focus-visible:outline-none focus-visible:outline-2 focus-visible:outline-ring/50',
                        // Selected is a marked chip on the chrome, not a second
                        // primary button beside the teal one.
                        active
                          ? 'border-ring bg-muted text-foreground'
                          : 'border-border bg-background text-muted-foreground hover:bg-muted hover:text-foreground',
                      ].join(' ')}
                    >
                      {t('horizons.short', { years })}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <Button
            type="submit"
            disabled={loading || !canSubmit}
            data-testid="valuation-submit"
            className="w-full gap-2 disabled:bg-muted disabled:text-muted-foreground disabled:opacity-100"
          >
            {loading ? (
              <>
                <Loader2 className="size-4 animate-spin" aria-hidden />
                {mode === 'address' ? t('form.estimatingValuation') : t('form.estimating')}
              </>
            ) : (
              <>
                {mode === 'address' ? (
                  <Scale className="size-4" aria-hidden />
                ) : (
                  <TrendingUp className="size-4" aria-hidden />
                )}
                {mode === 'address' ? t('form.getValuation') : t('form.getForecast')}
              </>
            )}
          </Button>

          {mode === 'features' ? (
            <span className="text-annot text-muted-foreground">{t('form.enableHint')}</span>
          ) : null}
        </form>

        <div className="flex min-w-0 flex-col gap-6">
          {error ? (
            <ErrorState
              title={mode === 'address' ? t('errors.valuationFailed') : t('errors.forecastFailed')}
              description={error}
            />
          ) : null}

          {registerResult ? (
            <>
              <RegisterValuation result={registerResult} />
              {shareUrl ? <ValuationShare url={shareUrl} openLabel={t('share.open')} /> : null}
            </>
          ) : result ? (
            <>
              <ForecastLedger result={result} />

              <ForecastChart result={result} />

              <div className="grid gap-6 md:grid-cols-2">
                <section className="flex flex-col gap-2">
                  <h2 className="text-app font-semibold text-foreground">
                    {t('result.keyDrivers')}
                  </h2>
                  {result.drivers && result.drivers.length ? (
                    <ul className="border-t border-foreground">
                      {result.drivers.map((driver, index) => (
                        <li
                          key={`${driver}-${index}`}
                          className="border-b border-border py-2.5 text-app leading-5 text-foreground"
                        >
                          {driver}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-app text-muted-foreground">{t('result.noDrivers')}</p>
                  )}
                </section>

                <section className="flex flex-col gap-2">
                  <h2 className="text-app font-semibold text-foreground">
                    {t('result.confidence')}
                  </h2>
                  <p className="font-mono text-h3 font-semibold leading-6 text-foreground">
                    {Math.round(result.confidence * 100)}%
                  </p>
                  <p className="text-annot text-muted-foreground">
                    {t('result.comparablesUsed')}: {result.comparables_used}
                  </p>
                  {result.median_price_per_sqm ? (
                    <p className="text-annot text-muted-foreground">
                      {t('result.cityMedian')}:{' '}
                      {formatPrice(
                        result.median_price_per_sqm,
                        priceCurrency(result.currency),
                        locale
                      )}
                      /m²
                    </p>
                  ) : null}
                  {result.neighborhood_median_price_per_sqm ? (
                    <p className="text-annot text-muted-foreground">
                      {t('result.neighborhoodMedian')}:{' '}
                      {formatPrice(
                        result.neighborhood_median_price_per_sqm,
                        priceCurrency(result.currency),
                        locale
                      )}
                      /m²
                    </p>
                  ) : null}
                  {result.explanation ? (
                    <p className="text-app leading-5 text-muted-foreground">{result.explanation}</p>
                  ) : null}
                  <p className="text-annot text-muted-foreground">{result.disclaimer}</p>
                  <Link
                    href={`/${locale}/cma`}
                    className="text-app font-medium text-foreground hover:underline"
                  >
                    {t('result.buildCma')}
                  </Link>
                </section>
              </div>
            </>
          ) : (
            <EmptyState
              title={mode === 'address' ? t('empty.titleAddress') : t('empty.title')}
              description={
                mode === 'address' ? t('empty.descriptionAddress') : t('empty.description')
              }
            />
          )}
        </div>
      </div>
    </div>
  );
}

interface FieldProps {
  label: string;
  value: string;
  onChange: (v: string) => void;
  disabled?: boolean;
  placeholder?: string;
  inputMode?: 'text' | 'numeric' | 'decimal';
}

function Field({ label, value, onChange, disabled, placeholder, inputMode }: FieldProps) {
  // The label is tied to the input it names: a label that is not associated
  // with a control is a caption, and the field it sits above is unnamed.
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-annot font-medium text-foreground">
        {label}
      </label>
      <input
        id={id}
        type="text"
        inputMode={inputMode ?? 'text'}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        disabled={disabled}
        className="h-9 rounded-md border border-input bg-background px-2.5 font-mono text-label text-foreground outline-none focus-visible:outline-2 focus-visible:outline-ring/50"
      />
    </div>
  );
}
