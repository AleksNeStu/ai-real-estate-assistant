import { ClientView } from '@/components/workspace/client-view';

export default async function ClientPage({ params }: { params: Promise<{ id: string }> }) {
  return <ClientView id={(await params).id} />;
}
