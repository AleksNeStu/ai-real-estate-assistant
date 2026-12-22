import { setRequestLocale } from 'next-intl/server';

import { AGENT_CATALOGUE_SIZE, DEFAULT_AGENT_SORT } from '@/components/agents/agent-filter-defaults';
import { fetchServerAgents } from '@/lib/api/server';

import AgentsView from './agents-view';

/** The directory changes with the deployment, so the page is read per request. */
export const dynamic = 'force-dynamic';

export default async function AgentsPage({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  const directory = await fetchServerAgents(DEFAULT_AGENT_SORT, AGENT_CATALOGUE_SIZE);
  return <AgentsView initialAgents={directory?.items ?? null} />;
}
