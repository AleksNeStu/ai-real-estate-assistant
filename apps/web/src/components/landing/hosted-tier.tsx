import { getTranslations } from 'next-intl/server';

import { WaitlistForm } from '@/components/landing/waitlist-form';
import { OutboundLink } from '@/components/shell/outbound-link';
import { formatPlanAmount, PLAN_ORDER, PLANS } from '@/lib/plans';
import { LANDING_SLOTS, withUtm } from '@/lib/utm';

/**
 * The hosted tier.
 *
 * The commercial path of the product, told in the product's own flow: what it
 * costs, when it launches and the one field that reaches the studio. It sits
 * high on the landing because it answers the question every visitor arrives
 * with - "who runs this for me" - and the open-source material belongs
 * further down the page.
 */
export async function HostedTier() {
  const t = await getTranslations('landing');

  return (
    <section id="hosted" className="mx-auto w-full max-w-page scroll-mt-16 px-6 pt-24">
      <div className="mb-8 flex max-w-measure flex-col gap-3">
        <h2 className="text-section font-semibold">{t('exits.hosted.title')}</h2>
        <p className="text-muted-foreground">{t('exits.hosted.body')}</p>
      </div>

      <div className="grid grid-cols-1 overflow-hidden rounded-lg border border-border bg-muted lg:grid-cols-2">
        <div className="flex flex-col gap-5 p-6">
          <span className="text-annot font-medium text-warning">
            {t('exits.hosted.badge')}
          </span>

          <table className="text-label">
            {/* The caption names the table for a screen reader; the row
                headers name their own row, so the price of each tier is
                read together with the tier it belongs to (WCAG 1.3.1). */}
            <caption className="sr-only">{t('exits.hosted.priceCaption')}</caption>
            <tbody>
              {PLAN_ORDER.map((id) => {
                // The price is read from the plans module, never from a
                // catalogue: one number, one place.
                const plan = PLANS[id];
                const amount = formatPlanAmount(plan);
                const value =
                  amount === null
                    ? t('exits.hosted.priceCustom')
                    : plan.period === 'month'
                      ? t('exits.hosted.pricePerMonth', { price: amount })
                      : amount;
                return [t(`exits.hosted.price${id[0].toUpperCase()}${id.slice(1)}`), value];
              }).map(([label, value], index) => (
                <tr key={label} className={index === 2 ? 'border-y border-border' : 'border-t border-border'}>
                  <th scope="row" className="py-1.75 text-left font-normal">
                    {label}
                  </th>
                  <td className="py-1.75 text-right font-mono text-label font-semibold">{value}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="m-0 text-annot text-muted-foreground">{t('compare.noteRight')}</p>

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

        <div className="flex flex-col justify-end gap-3.5 border-t border-border p-6 lg:border-l lg:border-t-0">
          <WaitlistForm />
        </div>
      </div>
    </section>
  );
}
