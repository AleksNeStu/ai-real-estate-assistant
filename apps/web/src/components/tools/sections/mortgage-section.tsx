'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { calculateMortgage } from '@/lib/api';
import { DEFAULT_CURRENCY } from '@/lib/format';
import { MORTGAGE_DEFAULTS } from '@/lib/mortgage';
import { resolveLocale } from '@/lib/format';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm, parseNumber } from '../tool-form';
import { useToolCall } from '../use-tool-call';

export function MortgageSection() {
  const t = useTranslations('pages.tools');
  const locale = useLocale();
  const [price, setPrice] = useState('');
  const [down, setDown] = useState(String(MORTGAGE_DEFAULTS.downPaymentPercent));
  const [rate, setRate] = useState(String(MORTGAGE_DEFAULTS.interestRate));
  const [years, setYears] = useState(String(MORTGAGE_DEFAULTS.loanYears));
  const call = useToolCall<{ monthly_payment: number }>();

  const submit = () => {
    const fields: Array<[string, string]> = [
      [price, t('propertyPrice')],
      [down, t('mortgage.downPayment')],
      [rate, t('mortgage.interestRate')],
      [years, t('mortgage.loanYears')],
    ];
    for (const [value, label] of fields) {
      if (parseNumber(value) === null) {
        // Nothing is sent: an empty field is a sentence, not a NaN request.
        call.invalid(t('validation.number', { field: label }));
        return;
      }
    }
    void call.run(() =>
      calculateMortgage({
        property_price: parseNumber(price)!,
        down_payment_percent: parseNumber(down)!,
        interest_rate: parseNumber(rate)!,
        loan_years: Math.round(parseNumber(years)!),
      })
    );
  };

  const payment = call.data
    ? new Intl.NumberFormat(resolveLocale(locale), {
        style: 'currency',
        currency: DEFAULT_CURRENCY,
        maximumFractionDigits: 2,
      }).format(call.data.monthly_payment)
    : null;

  return (
    <ToolForm
      title={t('mortgage.title')}
      onSubmit={submit}
      error={call.error}
      hint={call.hint}
      actions={
        <Button type="submit" disabled={call.loading}>
          {call.loading ? t('mortgage.calculating') : t('mortgage.calculate')}
        </Button>
      }
      output={
        call.data ? (
          <ToolOutput name="mortgage_calculator" raw={call.data}>
            <p className="m-0">{t('mortgage.monthlyPayment', { amount: payment ?? '—' })}</p>
          </ToolOutput>
        ) : null
      }
    >
      <div className="grid grid-cols-2 gap-3">
        <ToolField
          id="mortgage-price"
          label={t('propertyPrice')}
          placeholder={t('propertyPrice')}
          inputMode="decimal"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
        />
        <ToolField
          id="mortgage-down"
          label={t('mortgage.downPayment')}
          placeholder={t('mortgage.downPayment')}
          inputMode="decimal"
          value={down}
          onChange={(e) => setDown(e.target.value)}
        />
        <ToolField
          id="mortgage-rate"
          label={t('mortgage.interestRate')}
          placeholder={t('mortgage.interestRate')}
          inputMode="decimal"
          value={rate}
          onChange={(e) => setRate(e.target.value)}
        />
        <ToolField
          id="mortgage-years"
          label={t('mortgage.loanYears')}
          placeholder={t('mortgage.loanYears')}
          inputMode="numeric"
          value={years}
          onChange={(e) => setYears(e.target.value)}
        />
      </div>
    </ToolForm>
  );
}
