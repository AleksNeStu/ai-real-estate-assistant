import { getTranslations } from 'next-intl/server';
import { SectionSplit } from '@/components/landing/section';

/**
 * The comparison table, the second half of the plans block.
 *
 * Four states, and the difference between them is the whole point: what is in
 * this repository, what in it needs an account, what in it needs your own
 * key, and what only the hosted tier has.
 */
const STATE_DOT: Record<string, string> = {
  inRepo: 'bg-success',
  account: 'bg-foreground',
  key: 'bg-warning',
  hosted: 'border border-muted-foreground bg-transparent',
};

export async function CompareTable() {
  const t = await getTranslations('landing');
  const rows = t.raw('compare.rows') as {
    cap: string;
    repo: string;
    repoState: string;
    pv: string;
  }[];

  const legend = [
    { label: t('compare.legendInRepo'), dot: 'bg-success' },
    { label: t('compare.legendAccount'), dot: 'bg-foreground' },
    { label: t('compare.legendKey'), dot: 'bg-warning' },
    { label: t('compare.legendHosted'), dot: 'border border-muted-foreground bg-transparent' },
  ];

  return (
    <div id="compare" className="scroll-mt-24 pt-16">
      <SectionSplit
        head={
          <>
            <h3 className="text-title font-semibold">{t('compare.title')}</h3>
            <p className="max-w-measure text-muted-foreground">{t('compare.body')}</p>
            <div className="mt-2 flex flex-col gap-1.5 text-label">
              {legend.map((entry) => (
                <span key={entry.label} className="flex items-center gap-2">
                  <span className={`h-2 w-2 rounded-full ${entry.dot}`} />
                  {entry.label}
                </span>
              ))}
            </div>
          </>
        }
      >
        <div>
          <table className="w-full border-collapse text-app">
            {/* The caption names the table for a screen reader, and every
                header carries its scope, so the cell under "In this
                repository" is read against the right column (WCAG 1.3.1). */}
            <caption className="sr-only">{t('compare.caption')}</caption>
            <thead>
              <tr className="border-b border-foreground text-left">
                <th scope="col" className="py-2.5 text-label font-medium text-muted-foreground">
                  {t('compare.columnCapability')}
                </th>
                <th scope="col" className="w-1/3 py-2.5 pr-2 font-semibold sm:w-65">
                  {t('compare.columnRepo')}
                </th>
                <th scope="col" className="w-1/4 py-2.5 font-semibold sm:w-50">
                  {t('compare.columnHosted')}
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.cap} className="border-b border-border">
                  <th
                    scope="row"
                    className="py-2.5 pr-3 text-left text-label font-normal sm:pr-4 sm:text-app"
                  >
                    {row.cap}
                  </th>
                  <td className="py-2.5 pr-2 text-label sm:text-app">
                    <span className="inline-flex items-baseline gap-2">
                      <span
                        className={`h-2 w-2 rounded-full ${STATE_DOT[row.repoState] ?? 'bg-foreground'}`}
                      />
                      <span>{row.repo}</span>
                    </span>
                  </td>
                  <td className="py-2.5 text-label">{row.pv}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {/* The prices are stated once, in the plans above. */}
          <p className="mt-3.5 text-label text-muted-foreground">{t('compare.noteRight')}</p>
        </div>
      </SectionSplit>
    </div>
  );
}
