'use client';

import { useState, type ComponentType } from 'react';
import dynamic from 'next/dynamic';
import { useTranslations } from 'next-intl';

import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';

/**
 * The tools of the assistant, in one console.
 *
 * The prototype puts the five calculators behind a row of tabs, so only one
 * of them is on the screen at a time and the screen stays an instrument
 * rather than a stack of panels. The calculators themselves are not rebuilt
 * here: each one is the tool the assistant calls, imported lazily, and the
 * space it needs is held open while it arrives.
 *
 * The tab row is a row of labels with a rule under the one that is open -
 * the same shape the prototype draws, and the same shape the route uses for
 * its own tabs.
 */

const ToolPlaceholder = () => (
  <div className="h-64 w-full animate-pulse rounded-lg bg-muted" aria-hidden="true" />
);

const MortgageCalculator = dynamic(
  () =>
    import('@/components/analytics/mortgage-calculator').then((m) => ({
      default: m.MortgageCalculator,
    })),
  { ssr: false, loading: () => <ToolPlaceholder /> }
);

const InvestmentAnalyzer = dynamic(
  () =>
    import('@/components/analytics/investment-analyzer').then((m) => ({
      default: m.InvestmentAnalyzer,
    })),
  { ssr: false, loading: () => <ToolPlaceholder /> }
);

const AdvancedInvestmentAnalyzer = dynamic(
  () =>
    import('@/components/analytics/advanced-investment-analyzer').then((m) => ({
      default: m.AdvancedInvestmentAnalyzer,
    })),
  { ssr: false, loading: () => <ToolPlaceholder /> }
);

const PortfolioAnalyzer = dynamic(
  () =>
    import('@/components/analytics/portfolio-analyzer').then((m) => ({
      default: m.PortfolioAnalyzer,
    })),
  { ssr: false, loading: () => <ToolPlaceholder /> }
);

const RentVsBuyCalculator = dynamic(
  () =>
    import('@/components/analytics/rent-vs-buy-calculator').then((m) => ({
      default: m.RentVsBuyCalculator,
    })),
  { ssr: false, loading: () => <ToolPlaceholder /> }
);

interface Tool {
  id: string;
  /** The label of the tab, and the key the catalogue holds it under. */
  label: string;
  Component: ComponentType;
}

export function AnalyticsConsole() {
  const t = useTranslations('pages.analytics');

  const tools: Tool[] = [
    { id: 'mortgage', label: t('tools.mortgage'), Component: MortgageCalculator },
    { id: 'investment', label: t('tools.investment'), Component: InvestmentAnalyzer },
    { id: 'advanced', label: t('tools.advanced'), Component: AdvancedInvestmentAnalyzer },
    { id: 'portfolio', label: t('tools.portfolio'), Component: PortfolioAnalyzer },
    { id: 'rentVsBuy', label: t('tools.rentVsBuy'), Component: RentVsBuyCalculator },
  ];
  const [active, setActive] = useState(tools[0].id);

  return (
    // The tab row is the shared Tabs primitive: arrow keys move between the
    // tools, Home and End jump to the ends, and the open tool is the panel.
    <Tabs value={active} onValueChange={setActive}>
      <TabsList aria-label={t('tools.label')}>
        {tools.map((tool) => (
          <TabsTrigger key={tool.id} value={tool.id}>
            {tool.label}
          </TabsTrigger>
        ))}
      </TabsList>
      {tools.map(({ id, label, Component }) => (
        <TabsContent key={id} value={id} className="pt-4">
          {/* The calculator carries its visible title; the outline still needs
              the level between the page head and that title, so the tab's
              name is the section heading for assistive technology. */}
          <h2 className="sr-only">{label}</h2>
          {id === active ? <Component /> : null}
        </TabsContent>
      ))}
    </Tabs>
  );
}
