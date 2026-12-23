import { ValuationView } from '@/components/workspace/valuation-view';

export default async function ValuationPage({ params }: { params: Promise<{ id: string }> }) {
  return <ValuationView id={(await params).id} />;
}
