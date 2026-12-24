import { getTranslations } from 'next-intl/server';

import { LANDING_SLOTS, withSlot } from '@/lib/utm';
import { Section, SectionSplit } from '@/components/landing/section';

/**
 * The features ledger.
 *
 * What an agency came for stands first: the price analysis and the workspace.
 * Each line is a link into the part of the demo it describes. A ledger and not
 * a grid of cards: these are lines of an argument, not objects.
 */
export async function FeatureLedger({ locale }: { locale: string }) {
  const t = await getTranslations('landing');
  const features = [7, 8, 1, 2, 3, 4, 5, 6].map((index) => ({
    title: t(`features.${index}.title`),
    text: t(`features.${index}.text`),
    route: t(`features.${index}.route`),
  }));

  return (
    <Section id="features" tone="band" reveal>
      <SectionSplit
        head={
          <>
            <h2 className="text-section font-semibold">{t('features.title')}</h2>
            <p className="max-w-measure text-muted-foreground">{t('features.body')}</p>
          </>
        }
      >
        <div className="border-t border-foreground">
          {features.map((feature) => (
            <a
              key={feature.title}
              href={withSlot(`/${locale}${feature.route}`, LANDING_SLOTS.features)}
              className="grid grid-cols-1 items-baseline gap-6 border-b border-border py-4.5 transition-colors hover:bg-muted/50 sm:grid-cols-[200px_minmax(0,1fr)_190px]"
            >
              <span className="font-semibold">{feature.title}</span>
              <span className="text-body text-muted-foreground">{feature.text}</span>
              <span className="whitespace-nowrap text-right font-mono text-label text-foreground">
                {feature.route} →
              </span>
            </a>
          ))}
        </div>
      </SectionSplit>
    </Section>
  );
}
