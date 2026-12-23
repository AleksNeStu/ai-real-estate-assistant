import { formatPrice, isRentalListing, priceCurrency, resolveLocale } from './format';
import type { Property } from './types';

/** The words of a draft: `workspace.draft` of the message catalogue. */
type Words = (key: string, values?: Record<string, string | number>) => string;

export interface DraftFacts {
  /** Who the letter is for. */
  client: string;
  /** Who signs it. */
  agent?: string | null;
  /** The listing the client asked about, when the catalogue has it. */
  listing?: Pick<
    Property,
    'title' | 'city' | 'price' | 'currency' | 'listing_type' | 'area_sqm' | 'rooms'
  > | null;
}

/**
 * A first version of an answer, for the agent to finish.
 *
 * It is put together from what is on the screen and nothing else: no model writes
 * it, so it promises nothing and knows nothing the agent did not. A fact that is
 * missing leaves its line out.
 */
export function replyDraft(t: Words, locale: string, { client, agent, listing }: DraftFacts): string {
  const name = listing?.title || listing?.city;
  const number = new Intl.NumberFormat(resolveLocale(locale), { maximumFractionDigits: 1 });
  const price =
    listing?.price && formatPrice(listing.price, priceCurrency(listing.currency), locale);
  const facts = [
    price && (isRentalListing(listing) ? t('perMonth', { price }) : price),
    listing?.area_sqm && `${number.format(listing.area_sqm)} m²`,
    listing?.rooms && t('rooms', { count: listing.rooms }),
  ].filter(Boolean);

  return [
    t('greeting', { name: client }),
    name ? t('thanksFor', { listing: name }) : t('thanks'),
    facts.length ? t('facts', { facts: facts.join(', ') }) : null,
    t('question'),
    agent ? t('signed', { agent }) : t('regards'),
  ]
    .filter(Boolean)
    .join('\n\n');
}

/** The address that opens the letter in the agent's own mail. */
export const letterTo = (email: string, subject: string, body: string): string =>
  `mailto:${encodeURIComponent(email).replaceAll('%40', '@')}?subject=${encodeURIComponent(subject)}` +
  // A line of a letter ends with both characters.
  `&body=${encodeURIComponent(body.replaceAll('\n', '\r\n'))}`;
