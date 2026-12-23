'use client';

import { useTranslations } from 'next-intl';

import { ApiError } from '@/lib/api';

import { FailureNote } from './failure';

/** The refusals that have a sentence of their own in the catalogue. */
const REFUSALS = new Set([
  'already_member',
  'exists',
  'last_owner',
  'no_agency',
  'no_invitation',
  'no_member',
  'not_administrator',
  'owner_only',
  'too_many',
]);

/** Why the agency did not change, in the words of the reader. */
export function AgencyFailure({ error }: { error: unknown }) {
  const t = useTranslations('workspace.agency.refused');
  const code = error instanceof ApiError ? error.code : undefined;
  return <FailureNote error={code && REFUSALS.has(code) ? t(code) : error} />;
}
