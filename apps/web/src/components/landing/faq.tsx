import { getTranslations } from 'next-intl/server';

import { OutboundLink } from '@/components/shell/outbound-link';
import { absoluteUrl } from '@/lib/site';
import { buildFaqStructuredData } from '@/lib/structured-data';
import { LANDING_SLOTS, withUtm } from '@/lib/utm';
import { Section } from '@/components/landing/section';

/**
 * The FAQ.
 *
 * Eight questions, answered the way the README answers them. The FAQPage of
 * the structured data is built from the same strings, on the same page.
 */
export async function Faq({ locale }: { locale: string }) {
  const t = await getTranslations('landing');
  const items = [7, 2, 3, 8, 1, 5, 4, 6].map((index) => ({
    question: t(`faq.q${index}`),
    answer: t(`faq.a${index}`),
  }));

  return (
    <Section id="faq" className="pb-28">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify(
            buildFaqStructuredData(items, { url: absoluteUrl(`/${locale}`), locale })
          ),
        }}
      />
      <div className="grid grid-cols-1 gap-14 lg:grid-cols-[360px_minmax(0,1fr)]">
        <div className="flex flex-col gap-3">
          <h2 className="text-section font-semibold">{t('faq.title')}</h2>
          <OutboundLink
            outboundTarget="github"
            campaign="oss"
            slot={LANDING_SLOTS.faqAsk}
            href={withUtm('https://github.com/AleksNeStu/ai-real-estate-assistant/discussions', {
              medium: 'landing',
              campaign: 'oss',
              content: LANDING_SLOTS.faqAsk,
            })}
            className="inline-flex items-center py-2.5 text-app font-medium text-foreground hover:underline md:py-0"
          >
            {t('faq.ask')} →
          </OutboundLink>
        </div>

        <div className="border-t border-foreground">
          {items.map(({ question, answer }, position) => (
            <details
              key={question}
              className="group border-b border-border"
              open={position === 0}
            >
              <summary className="flex cursor-pointer list-none items-center justify-between gap-6 py-4.5 text-lede font-medium">
                {question}
                {/* The plus is the affordance, not the name: a screen reader
                    read it out in every question. */}
                <span
                  aria-hidden="true"
                  className="font-mono text-lede text-muted-foreground transition-transform group-open:rotate-45"
                >
                  +
                </span>
              </summary>
              <p className="m-0 max-w-measure pr-14 pb-5 text-muted-foreground">
                {answer}
              </p>
            </details>
          ))}
        </div>
      </div>
    </Section>
  );
}
