/**
 * The plans and their prices - the one place a price is written.
 *
 * The free plan is this repository. The hosted one is PropVector AI, and it is
 * planned: there is no checkout, so whatever shows its price says so beside it.
 * Every surface that names a price reads it from here, so a price cannot drift
 * between the landing, the gate and the structured data.
 */

export type PlanId = 'free' | 'hosted';

export interface Plan {
  id: PlanId;
  currency: 'EUR';
  /** What a month costs, paid month by month. */
  monthly: number;
  /** What a month costs when a year is paid at once. */
  yearly: number;
  /** How many people of an agency it is for; a free installation counts nobody. */
  people: number | null;
  trialDays: number | null;
}

export const PLANS: Record<PlanId, Plan> = {
  free: { id: 'free', currency: 'EUR', monthly: 0, yearly: 0, people: null, trialDays: null },
  hosted: { id: 'hosted', currency: 'EUR', monthly: 22, yearly: 18, people: 3, trialDays: 14 },
};

export const PLAN_ORDER: PlanId[] = ['free', 'hosted'];
