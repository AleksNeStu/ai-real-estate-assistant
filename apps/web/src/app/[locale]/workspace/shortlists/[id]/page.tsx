import { ShortlistView } from '@/components/workspace/shortlist-view';

export default async function ShortlistPage({ params }: { params: Promise<{ id: string }> }) {
  return <ShortlistView id={(await params).id} />;
}
