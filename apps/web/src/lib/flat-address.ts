import type { ValuedFlat } from './types';

/** The address of a valued flat in one line. */
export const flatAddress = ({
  street,
  number,
  city,
}: Pick<ValuedFlat, 'street' | 'number' | 'city'>): string =>
  [[street, number].filter(Boolean).join(' '), city].filter(Boolean).join(', ');
