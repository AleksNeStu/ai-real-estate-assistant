'use client';

import { useCallback, useEffect, useState } from 'react';

import { useAuth } from '@/contexts/AuthContext';
import { getAgency } from '@/lib/api';
import { isAgent } from '@/lib/roles';
import type { Agency } from '@/lib/types';

/**
 * The agency of the signed-in agent, and whether they only look on in it.
 *
 * A viewer is offered nothing that changes a workspace. While the answer is on
 * its way, or when it does not come, everything is offered: the API decides.
 */
export function useAgency() {
  const { user } = useAuth();
  const asks = isAgent(user);
  const [agency, setAgency] = useState<Agency | null>(null);
  const [failed, setFailed] = useState<unknown>(null);

  const reload = useCallback(async () => {
    try {
      setAgency(await getAgency());
      setFailed(null);
    } catch (error) {
      setFailed(error);
    }
  }, []);

  useEffect(() => {
    if (asks) void reload();
  }, [asks, reload]);

  return { agency, setAgency, failed, reload, looksOn: agency?.my_role === 'viewer' };
}
