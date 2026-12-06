import { DEFAULT_CURRENCY, formatPrice } from '@/lib/format';

/** A price the tool answered with, in the deployment currency; a dash when there is none. */
export function toolMoney(value: number | null | undefined, locale: string): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
  return formatPrice(value, DEFAULT_CURRENCY, locale);
}

/** A count the tool answered with; a dash when there is none. */
export function toolCount(value: number | null | undefined, locale: string): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
  return value.toLocaleString(locale);
}
