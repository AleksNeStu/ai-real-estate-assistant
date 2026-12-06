/**
 * What the operator can do about a tool that the backend has switched off.
 *
 * The backend's own sentence ("Data enrichment disabled") is for the logs; the
 * screen shows the visitor's language. This maps the known switch-off
 * sentences to the setting that turns the tool on.
 */
export type ToolTranslator = (key: string) => string;

const HINTS: Array<[string, string]> = [
  ['Data enrichment disabled', 'hints.dataEnrichment'],
  ['CRM connector not configured', 'hints.crm'],
  ['Valuation disabled', 'hints.valuation'],
  ['Legal check disabled', 'hints.legalCheck'],
  ['Vector store unavailable', 'hints.vectorStore'],
];

export function getToolHint(error: string, t: ToolTranslator): string | null {
  for (const [needle, key] of HINTS) {
    if (error.includes(needle)) return t(key);
  }
  return null;
}
