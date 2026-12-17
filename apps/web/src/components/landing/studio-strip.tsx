import { getTranslations } from 'next-intl/server';

import { OutboundLink } from '@/components/shell/outbound-link';
import { LANDING_SLOTS, withUtm } from '@/lib/utm';
import { Section } from '@/components/landing/section';

/**
 * The studio strip.
 *
 * Four entries: the hosted version of this project, the studio that
 * maintains it, and the two GitHub homes behind it - the author and the
 * studio's organisation. The other products of the studio are not advertised
 * here - they are still in development, and this page must not promise them.
 */
export async function StudioStrip() {
  const t = await getTranslations('landing');

  const entries = [
    {
      name: t('studio.propvector.name'),
      body: t('studio.propvector.body'),
      url: 'https://propvectorai.com/',
      urlLabel: t('studio.propvector.url'),
      campaign: 'propvector' as const,
      slot: LANDING_SLOTS.studioStrip,
    },
    {
      name: t('studio.nestlab.name'),
      body: t('studio.nestlab.body'),
      url: 'https://nestlab.tech/',
      urlLabel: t('studio.nestlab.url'),
      campaign: 'studio' as const,
      slot: LANDING_SLOTS.studioStrip,
    },
    {
      name: t('studio.author.name'),
      body: t('studio.author.body'),
      url: 'https://github.com/AleksNeStu',
      urlLabel: t('studio.author.url'),
      campaign: 'studio' as const,
      slot: LANDING_SLOTS.exitProfile,
    },
    {
      name: t('studio.org.name'),
      body: t('studio.org.body'),
      url: 'https://github.com/NestLab-Tech',
      urlLabel: t('studio.org.url'),
      campaign: 'studio' as const,
      slot: LANDING_SLOTS.exitProfile,
    },
  ];

  return (
    <Section>
      <div className="grid grid-cols-1 gap-14 lg:grid-cols-[360px_minmax(0,1fr)]">
        <h2 className="text-section font-semibold">{t('studio.title')}</h2>

        <div className="border-t border-foreground">
          {entries.map((entry) => (
            <OutboundLink
              key={entry.name}
              outboundTarget={entry.name}
              campaign={entry.campaign}
              slot={entry.slot}
              href={withUtm(entry.url, {
                medium: 'landing',
                campaign: entry.campaign,
                content: entry.slot,
              })}
              className="grid grid-cols-1 items-baseline gap-6 border-b border-border py-4.5 transition-colors hover:bg-muted/50 sm:grid-cols-[230px_minmax(0,1fr)] lg:grid-cols-[230px_minmax(0,1fr)_auto]"
            >
              <span className="font-semibold">{entry.name}</span>
              <span className="text-body text-muted-foreground">{entry.body}</span>
              <span className="font-mono text-label sm:col-start-2 lg:col-start-auto lg:whitespace-nowrap lg:text-right">
                {entry.urlLabel} ↗
              </span>
            </OutboundLink>
          ))}
        </div>
      </div>
    </Section>
  );
}
