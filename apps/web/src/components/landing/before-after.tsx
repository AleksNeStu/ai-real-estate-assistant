import { getTranslations } from 'next-intl/server';
import { Section } from '@/components/landing/section';

/**
 * Before, and with the assistant.
 *
 * Four rows of the same work done two ways. It is a ledger, not a pair of
 * cards: the reader compares across a row, so the two columns share a rule.
 * Every "with" cell is something the demo does today - nothing here is a
 * promise about a later release.
 */
export const BEFORE_AFTER_ROWS = [1, 2, 3, 4] as const;

export async function BeforeAfter() {
  const t = await getTranslations('landing.beforeAfter');

  return (
    <Section id="before-after" reveal>
      <div className="grid grid-cols-1 gap-14 lg:grid-cols-[360px_minmax(0,1fr)]">
        <div className="flex flex-col gap-3">
          <h2 className="text-section font-semibold">{t('title')}</h2>
          <p className="max-w-measure text-muted-foreground">{t('body')}</p>
        </div>

        <table className="w-full border-collapse text-left">
          <caption className="sr-only">{t('caption')}</caption>
          <thead>
            <tr className="border-b border-foreground">
              <th scope="col" className="w-1/2 py-2.5 pr-6 text-label font-medium text-muted-foreground">
                {t('before')}
              </th>
              <th scope="col" className="w-1/2 py-2.5 text-label font-medium text-foreground">
                {t('with')}
              </th>
            </tr>
          </thead>
          <tbody>
            {BEFORE_AFTER_ROWS.map((row) => (
              <tr key={row} className="border-b border-border align-baseline">
                <td className="py-4 pr-6 text-body text-muted-foreground">{t(`rows.${row}.before`)}</td>
                <td className="py-4 text-body text-foreground">{t(`rows.${row}.with`)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Section>
  );
}
