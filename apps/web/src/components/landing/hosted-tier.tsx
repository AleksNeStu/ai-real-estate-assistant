import { getTranslations } from 'next-intl/server';

import { CompareTable } from '@/components/landing/compare-table';
import { WaitlistForm } from '@/components/landing/waitlist-form';
import { OutboundLink } from '@/components/shell/outbound-link';
import { formatPlanAmount, PLAN_ORDER, PLANS } from '@/lib/plans';
import { LANDING_SLOTS, withUtm } from '@/lib/utm';
import { Section } from '@/components/landing/section';

/**
 * The plans, and what each one holds.
 *
 * One block answers "what does it cost" and "what do I get": three plans, the
 * one field that reaches the studio, and the comparison under them. The free
 * plan is this repository, whole. The other two are the hosted version, which
 * has not launched - the block says so and offers the only thing it can, one
 * e-mail at launch.
 */
export async function HostedTier() {
  const t = await getTranslations('landing');

  // The price is read from the plans module, never from a catalogue: one
  // number, one place.
  const plans = PLAN_ORDER.map((id) => {
    const plan = PLANS[id];
    const amount = formatPlanAmount(plan);
    return {
      id,
      name: t(`exits.hosted.price${id[0].toUpperCase()}${id.slice(1)}`),
      price:
        amount === null
          ? t('exits.hosted.priceCustom')
          : plan.period === 'month'
            ? t('exits.hosted.pricePerMonth', { price: amount })
            : amount,
      state: id === 'free' ? t('plans.available') : t('exits.hosted.badge'),
      text: t(`plans.${id}`),
    };
  });

  return (
    <Section id="hosted" tone="band">
      <div className="mb-10 grid grid-cols-1 gap-x-14 gap-y-4 lg:grid-cols-2">
        <h2 className="text-section font-semibold">{t('plans.title')}</h2>
        <p className="max-w-measure text-muted-foreground">{t('plans.body')}</p>
      </div>

      <ul
        className="m-0 grid list-none grid-cols-1 gap-4 p-0 md:grid-cols-3"
        aria-label={t('exits.hosted.priceCaption')}
      >
        {plans.map((plan) => (
          <li
            key={plan.id}
            className="flex flex-col gap-3 rounded-lg border border-border bg-card p-6"
          >
            <div className="flex items-baseline justify-between gap-3">
              <h3 className="text-h3 font-semibold">{plan.name}</h3>
              <span
                className={`text-annot font-medium ${plan.id === 'free' ? 'text-success' : 'text-warning'}`}
              >
                {plan.state}
              </span>
            </div>
            <span className="font-mono text-title font-semibold">{plan.price}</span>
            <p className="m-0 text-app text-muted-foreground">{plan.text}</p>
          </li>
        ))}
      </ul>

      <div className="mt-4 grid grid-cols-1 items-end gap-6 rounded-lg border border-border bg-card p-6 lg:grid-cols-2">
        <div className="flex flex-col items-start gap-2">
          <p className="m-0 max-w-measure text-app text-foreground">{t('exits.hosted.body')}</p>
          <OutboundLink
            outboundTarget="propvector"
            campaign="propvector"
            slot={LANDING_SLOTS.exitHosted}
            href={withUtm('https://propvectorai.com/', {
              medium: 'landing',
              campaign: 'propvector',
              content: LANDING_SLOTS.exitHosted,
            })}
            className="inline-flex items-center py-2.5 text-label font-medium text-foreground hover:underline focus-visible:outline-2 focus-visible:outline-ring md:py-0"
          >
            {t('exits.hosted.link')} ↗
          </OutboundLink>
        </div>
        <div className="flex flex-col gap-3.5">
          <WaitlistForm />
        </div>
      </div>

      <CompareTable />
    </Section>
  );
}
