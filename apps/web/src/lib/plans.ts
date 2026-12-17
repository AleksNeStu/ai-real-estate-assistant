/**
 * The plans and their prices - the one place a price is written.
 *
 * The free tier is this repository. Pro and Enterprise are the hosted tier
 * (PropVector AI) and they are a public roadmap, not a sales record: they may
 * move before launch. Every surface that names a price reads it from here,
 * so a price cannot drift between the landing, the gate and the comparison.
 */

export type PlanId = 'free' | 'pro' | 'enterprise';

export interface Plan {
  id: PlanId;
  /** The monthly amount, or null for a price that is agreed, not listed. */
  amount: number | null;
  currency: 'USD';
  period: 'month' | null;
}

export const PLANS: Record<PlanId, Plan> = {
  free: { id: 'free', amount: 0, currency: 'USD', period: null },
  pro: { id: 'pro', amount: 29, currency: 'USD', period: 'month' },
  enterprise: { id: 'enterprise', amount: null, currency: 'USD', period: null },
};

export const PLAN_ORDER: PlanId[] = ['free', 'pro', 'enterprise'];

/** The amount as money, without the period: `$0`, `$29`. Null for a custom price. */
export function formatPlanAmount(plan: Plan): string | null {
  if (plan.amount === null) return null;
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: plan.currency,
    maximumFractionDigits: 0,
  }).format(plan.amount);
}
