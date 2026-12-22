import { getTranslations } from 'next-intl/server';

import { CopyButton } from '@/components/landing/copy-button';
import { buttonVariants } from '@/components/ui/button';
import { GitHubStarButton } from '@/components/shell/github-star-button';
import { OutboundLink } from '@/components/shell/outbound-link';
import { LANDING_SLOTS, withUtm } from '@/lib/utm';
import { Section } from '@/components/landing/section';

/**
 * The open-source section.
 *
 * The material that speaks about the code rather than about the product: the
 * licence, the fork, the two commands that start it and the studio that
 * maintains it. It sits at the bottom of the landing on purpose - it is real
 * information a buyer deserves, but it is not what the first screen has to
 * answer.
 */
export async function OpenSource() {
  const t = await getTranslations('landing');

  const code = [
    t('exits.run.code1'),
    t('exits.run.code2'),
    t('exits.run.code3'),
    t('exits.run.code4'),
  ];

  return (
    <Section id="open" reveal>
      <div className="mb-8 flex max-w-measure flex-col gap-3">
        {/* The title is two lines at the desktop measure, and the break falls
            where the sentence falls — which leaves the last line a third of
            the one above it. The heading balances its own lines instead. */}
        <h2 className="text-section font-semibold">{t('opensource.title')}</h2>
        <p className="text-muted-foreground">{t('opensource.body')}</p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="flex flex-col gap-3.5 rounded-lg border border-border bg-card p-6">
          <div className="flex items-baseline justify-between gap-3">
            <h3 className="text-h3 font-semibold">{t('exits.run.title')}</h3>
            <span className="text-annot font-medium text-success">{t('exits.run.badge')}</span>
          </div>

          <div className="overflow-x-auto rounded-md border border-border bg-background px-3.5 py-3 font-mono text-annot leading-5 text-foreground">
            {code.map((line) => (
              <div key={line} className="flex gap-2">
                {line.startsWith('$') ? <span className="text-muted-foreground">$</span> : null}
                <span>{line.startsWith('$') ? line.slice(1).trim() : line}</span>
              </div>
            ))}
          </div>

          <CopyButton
            text={code
              .slice(0, 3)
              .map((line) => line.replace(/^\$\s*/, ''))
              .join('\n')}
          />

          <p className="max-w-measure text-app text-muted-foreground">{t('exits.run.body')}</p>

          <div className="mt-auto flex flex-col items-start gap-2">
            <OutboundLink
              outboundTarget="github"
              campaign="oss"
              slot={LANDING_SLOTS.exitFork}
              href={withUtm('https://github.com/AleksNeStu/ai-real-estate-assistant/fork', {
                medium: 'landing',
                campaign: 'oss',
                content: LANDING_SLOTS.exitFork,
              })}
              className={buttonVariants({ variant: 'ink' })}
            >
              {t('exits.run.ctaFork')}
            </OutboundLink>
            <GitHubStarButton slot={LANDING_SLOTS.exitStar} medium="landing" />
            <OutboundLink
              outboundTarget="github"
              campaign="oss"
              slot={LANDING_SLOTS.exitIssue}
              href={withUtm('https://github.com/AleksNeStu/ai-real-estate-assistant/issues', {
                medium: 'landing',
                campaign: 'oss',
                content: LANDING_SLOTS.exitIssue,
              })}
              className="inline-flex items-center py-2.5 text-label font-medium text-foreground hover:underline focus-visible:outline-2 focus-visible:outline-ring md:py-0"
            >
              {t('exits.run.ctaSuggest')} →
            </OutboundLink>
          </div>
        </div>

        <div className="flex flex-col gap-3.5 rounded-lg border border-border bg-card p-6">
          <div className="flex items-baseline justify-between gap-3">
            <h3 className="text-h3 font-semibold">{t('exits.studio.title')}</h3>
            <span className="text-annot font-medium text-muted-foreground">
              {t('exits.studio.badge')}
            </span>
          </div>

          <p className="max-w-measure text-app text-muted-foreground">{t('exits.studio.body')}</p>
          <p className="max-w-measure text-app">{t('exits.studio.body2')}</p>

          <div className="mt-auto flex flex-col items-start gap-2">
            <OutboundLink
              outboundTarget="nestlab"
              campaign="studio"
              slot={LANDING_SLOTS.exitStudio}
              href={withUtm('https://nestlab.tech/services', {
                medium: 'landing',
                campaign: 'studio',
                content: LANDING_SLOTS.exitStudio,
              })}
              className={buttonVariants({ variant: 'ink' })}
            >
              {t('exits.studio.ctaTalk')}
            </OutboundLink>
            <OutboundLink
              outboundTarget="github"
              campaign="studio"
              slot={LANDING_SLOTS.exitDiscussion}
              href={withUtm('https://github.com/AleksNeStu/ai-real-estate-assistant/discussions', {
                medium: 'landing',
                campaign: 'studio',
                content: LANDING_SLOTS.exitDiscussion,
              })}
              className="inline-flex items-center py-2.5 text-label font-medium text-foreground hover:underline focus-visible:outline-2 focus-visible:outline-ring md:py-0"
            >
              {t('exits.studio.ctaDiscussion')} →
            </OutboundLink>
          </div>
        </div>
      </div>
    </Section>
  );
}
