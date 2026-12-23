'use client';

import type { ReactNode } from 'react';

import { AccountGate } from '@/components/shell/gate';

/** The gate on the workspace: it says what an agent's account gives. */
export default function WorkspaceLayout({ children }: { children: ReactNode }) {
  return <AccountGate route="workspace">{children}</AccountGate>;
}
