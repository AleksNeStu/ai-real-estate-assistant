import { JoinView } from '@/components/workspace/join-view';

export default async function JoinPage({ params }: { params: Promise<{ token: string }> }) {
  return <JoinView token={(await params).token} />;
}
