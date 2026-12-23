/**
 * What the role of an account opens on the screens.
 *
 * The API decides; this keeps a screen from offering what the API refuses.
 */

const OPERATORS = ['admin', 'superuser'];

type Account = { role?: string } | null | undefined;

/** Whoever runs the deployment. */
export const isOperator = (account: Account): boolean =>
  OPERATORS.includes(account?.role ?? '');

/** Whoever has a workspace: an agent, or whoever runs the deployment. */
export const isAgent = (account: Account): boolean =>
  account?.role === 'agent' || isOperator(account);
