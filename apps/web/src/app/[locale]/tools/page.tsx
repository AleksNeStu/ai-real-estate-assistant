'use client';
import React, { useState } from 'react';
import { useTranslations } from 'next-intl';

import { PageHeader } from '@/components/ui/page-header';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { ToolRail, type ToolRailEntry } from '@/components/tools/tool-rail';
import { CompareSection } from '@/components/tools/sections/compare-section';
import { CrmSyncSection } from '@/components/tools/sections/crm-sync-section';
import { EnrichAddressSection } from '@/components/tools/sections/enrich-address-section';
import { LegalCheckSection } from '@/components/tools/sections/legal-check-section';
import { LocationAnalysisSection } from '@/components/tools/sections/location-analysis-section';
import { MortgageSection } from '@/components/tools/sections/mortgage-section';
import { NeighborhoodQualitySection } from '@/components/tools/sections/neighborhood-quality-section';
import { PriceAnalysisSection } from '@/components/tools/sections/price-analysis-section';
import { PromptTemplatesSection } from '@/components/tools/sections/prompt-templates-section';
import { ValuationSection } from '@/components/tools/sections/valuation-section';
import { pageShellClass } from '@/components/ui/page-shell';
import { cn } from '@/lib/utils';

export default function ToolsPage({ initialTool }: { initialTool?: string }) {
  const t = useTranslations('pages.tools');
  const [selected, setSelected] = useState(initialTool ?? 'tool-mortgage_calculator');

  // The console's tool list: what each tool calls itself, and whether it
  // can run as it stands. The console shows one tool at a time.
  const rail: ToolRailEntry[] = [
    { id: 'tool-mortgage_calculator', name: 'mortgage_calculator' },
    { id: 'tool-compare_properties', name: 'compare_properties' },
    { id: 'tool-price_analysis', name: 'price_analysis' },
    { id: 'tool-location_analysis', name: 'location_analysis' },
    { id: 'tool-neighborhood_quality', name: 'neighborhood_quality' },
    { id: 'tool-prompt_templates', name: 'prompt_templates' },
    { id: 'tool-valuation', name: 'valuation', status: 'needsConfig' },
    { id: 'tool-legal_check', name: 'legal_check', status: 'needsConfig' },
    { id: 'tool-enrich_address', name: 'enrich_address', status: 'needsConfig' },
    { id: 'tool-crm_sync_contact', name: 'crm_sync_contact', status: 'needsAccount' },
  ];

  // One form at a time: the console shows the tool the list picked.
  const sections: Record<string, React.ReactNode> = {
    'tool-mortgage_calculator': <MortgageSection />,
    'tool-compare_properties': <CompareSection />,
    'tool-price_analysis': <PriceAnalysisSection />,
    'tool-location_analysis': <LocationAnalysisSection />,
    'tool-neighborhood_quality': <NeighborhoodQualitySection />,
    'tool-prompt_templates': <PromptTemplatesSection />,
    'tool-valuation': <ValuationSection />,
    'tool-legal_check': <LegalCheckSection />,
    'tool-enrich_address': <EnrichAddressSection />,
    'tool-crm_sync_contact': <CrmSyncSection />,
  };

  return (
    <div className={cn(pageShellClass('page', true), 'flex-row gap-8')}>
      <div className="hidden w-70 shrink-0 lg:block">
        <div className="sticky top-20">
          <ToolRail tools={rail} selected={selected} onSelect={setSelected} />
        </div>
      </div>
      <div className="min-w-0 flex-1">
        <PageHeader title={t('title')} description={t('description')} />
        <div className="flex items-baseline justify-between gap-4 border-b border-border pb-3">
          <MonoAnnotation>{t('console.endpoint', { name: '{name}' })}</MonoAnnotation>
          <MonoAnnotation>{t('console.count', { count: rail.length })}</MonoAnnotation>
        </div>
        <select
          className="mt-4 w-full rounded-md border border-input bg-background px-3 py-2 text-app lg:hidden"
          value={selected}
          onChange={(event) => setSelected(event.target.value)}
          aria-label={t('console.tools')}
          data-testid="tools-select"
        >
          {rail.map((tool) => (
            <option key={tool.id} value={tool.id}>
              {tool.name}
            </option>
          ))}
        </select>
        <div className="mt-6">{sections[selected]}</div>
      </div>
    </div>
  );
}
