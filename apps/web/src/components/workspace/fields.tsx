/** The controls the forms of the workspace share. */

import { Label } from '@/components/ui/label';
import type { EnergyClass, LocationPrecision } from '@/lib/types';
import { cn } from '@/lib/utils';

export const FIELD_CLASS =
  'h-10 w-full rounded-md border border-input bg-background px-3 text-app text-foreground focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50';

export const CURRENCIES = ['PLN', 'EUR', 'USD', 'GBP', 'CZK', 'UAH'];
export const OFFERS = ['sale', 'rent', 'room', 'sublease'];
export const PROPERTY_TYPES = ['apartment', 'house', 'studio', 'loft', 'townhouse', 'other'];
export const ENERGY_CLASSES: EnergyClass[] = ['A+', 'A', 'B', 'C', 'D', 'E', 'F', 'G'];
export const PRECISIONS: LocationPrecision[] = ['exact', 'street', 'district', 'city'];

/** A control under its name. */
export function Field({
  id,
  label,
  hint,
  className,
  children,
}: {
  id: string;
  label: string;
  /** Tied to the control by `aria-describedby="<id>-hint"`. */
  hint?: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={cn('flex min-w-0 flex-col gap-1.5', className)}>
      <Label htmlFor={id}>{label}</Label>
      {children}
      {hint ? (
        <p id={`${id}-hint`} className="m-0 text-label text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

/** A choice from a list, with a line for no choice when there can be none. */
export function Choice({
  options,
  none,
  className,
  ...select
}: React.ComponentProps<'select'> & {
  options: ReadonlyArray<readonly [value: string, label: string]>;
  none?: string;
}) {
  return (
    <select {...select} className={cn(FIELD_CLASS, className)}>
      {none === undefined ? null : <option value="">{none}</option>}
      {options.map(([value, label]) => (
        <option key={value} value={value}>
          {label}
        </option>
      ))}
    </select>
  );
}
