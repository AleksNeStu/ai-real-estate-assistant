import { getTranslations } from 'next-intl/server';

import { OutboundLink } from '@/components/shell/outbound-link';
import { LANDING_SLOTS, withUtm } from '@/lib/utm';

/**
 * The FAQ.
 *
 * Six questions, answered the way the README answers them. The answers were
 * already written - they only had to be rendered.
 */
export async function Faq() {
  const t = await getTranslations('landing');
  const questions = [1, 2, 3, 4, 5, 6];

  return (
    <section id="faq" className="mx-auto w-full max-w-page scroll-mt-16 px-6 pb-28 pt-24">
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
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center py-2.5 text-app font-medium text-foreground hover:underline md:py-0"
          >
            {t('faq.ask')} →
          </OutboundLink>
        </div>

        <div className="border-t border-foreground">
          {questions.map((index) => (
            <details key={index} className="group border-b border-border" open={index === 1}>
              <summary className="flex cursor-pointer list-none items-center justify-between gap-6 py-4.5 text-lede font-medium">
                {t(`faq.q${index}`)}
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
                {t(`faq.a${index}`)}
              </p>
            </details>
          ))}
        </div>
      </div>
    </section>
  );
}
