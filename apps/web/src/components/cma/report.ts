import type { SharedCMAReport } from '@/lib/types';

/** What the report is about, in the words a person would use for the place. */
export function reportSubject(report: SharedCMAReport): string | null {
  return report.subject_address || report.subject_district || report.subject_city || null;
}
