import { ArrowRight } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';

/**
 * The address field of the landing - the page's one action.
 *
 * A plain GET form to the valuation, so it works before any script has loaded.
 * The page it opens sends the visitor to the answer for that address, which has
 * a link of its own. The hero and the closing section ask for the same thing,
 * and an address the register does not know is asked for once more.
 */
export function AddressForm({
  locale,
  slot,
  typed = {},
  asTool = false,
}: {
  locale: string;
  /** Where on the site the form stands, for the funnel. */
  slot: string;
  /** What the visitor typed before. */
  typed?: { city?: string; street?: string; area?: string };
  /** Names the form for an agent (WebMCP). One form of a page may carry the name. */
  asTool?: boolean;
}) {
  const t = useTranslations('landing.hero');

  const fields = [
    { name: 'city', example: 'Kraków', tool: 'The town, spelled in Polish.' },
    { name: 'street', example: 'Długa', tool: 'The street, spelled in Polish, without a number.' },
    { name: 'area', example: '55', tool: 'The floor area in square metres.' },
  ] as const;

  return (
    <form
      action={`/${locale}/valuation`}
      method="get"
      {...(asTool
        ? {
            toolname: 'open_price_answer',
            tooldescription:
              'Opens what flats like this one were sold for in Poland: the median from the official register of notarial prices, and the sales behind it.',
          }
        : {})}
      className="grid w-full max-w-3xl grid-cols-2 gap-1.5 rounded-xl border border-border bg-background p-1.5 md:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)_minmax(0,0.9fr)_auto]"
    >
      {fields.map(({ name, example, tool }) => (
        <label
          key={name}
          className={`flex min-w-0 flex-col gap-0.5 rounded-md border border-border px-3 py-1.5 focus-within:outline-2 focus-within:outline-ring ${
            name === 'city' ? 'col-span-2 md:col-span-1' : ''
          }`}
        >
          <span className="truncate text-annot text-muted-foreground">{t(name)}</span>
          <input
            name={name}
            type="text"
            required
            maxLength={80}
            defaultValue={typed[name]}
            placeholder={example}
            {...(name === 'area'
              ? { inputMode: 'decimal' as const, pattern: '[0-9]+([.,][0-9]+)?' }
              : {})}
            autoComplete="off"
            toolparamdescription={asTool ? tool : undefined}
            className="w-full min-w-0 border-0 bg-transparent p-0 text-body text-foreground placeholder:text-muted-foreground/70 focus-visible:outline-none"
          />
        </label>
      ))}
      <input type="hidden" name="from" value={slot} />
      <Button
        type="submit"
        className="col-span-2 h-auto min-h-12 gap-2 whitespace-normal px-4 text-body md:col-span-1"
      >
        {t('cta')}
        <ArrowRight className="size-4 shrink-0" aria-hidden="true" />
      </Button>
    </form>
  );
}
