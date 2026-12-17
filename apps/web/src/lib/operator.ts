/**
 * The operator of THIS deployment.
 *
 * WHY THE IDENTITY IS NOT IN THE TEXT
 *
 * The repository is public and anyone may deploy it: the studio's own
 * deployment at demo.propvectorai.com is one, a self-hoster's own server is
 * another. A legal page has to name the operator of the deployment it is
 * served from - GDPR Art. 13(1)(a) asks for the identity and the contact
 * details of the controller - and a notice that says only "the operator"
 * names nobody. But a public repository that carries one operator's name in
 * its source would publish that operator's address on every self-hoster's
 * deployment as well.
 *
 * So the identity is read from the RUNTIME environment, not baked into the
 * source: one image serves a deployment that declares an operator and a
 * deployment that declares none, and the second keeps the deployment-agnostic
 * wording it has always used. The same pattern as SEARCH_INDEXING and
 * CF_WEB_ANALYTICS_TOKEN - the value belongs to the deployment, not to the
 * build.
 *
 * THE KEYS
 *
 *   OPERATOR_NAME        the trade name of the operator      (required)
 *   OPERATOR_PERSON      the natural person behind it       (optional)
 *   OPERATOR_ADDRESS     the postal address                  (optional)
 *   OPERATOR_EMAIL       the general contact address         (required)
 *   OPERATOR_DSAR_EMAIL  the data-subject contact address    (optional)
 *   OPERATOR_IMPRINT_URL the full provider information       (optional)
 *
 * A trade name and a contact address are the disclosure: they name who runs
 * the deployment and how to reach them. The postal address and the natural
 * person are OPTIONAL, and a deployment that declares neither still gets a
 * complete notice - the pages name the operator and the address a visitor
 * writes to, and they do not publish a natural person or a postal address
 * that the operator has not chosen to publish. A name without a contact is
 * not a disclosure: there would be nowhere to ask.
 */

/** The operator that runs the deployment this page is served from. */
export interface OperatorIdentity {
  /** The trade name of the operator. */
  tradeName: string;
  /** The natural person behind the trade name, where one is named. */
  person?: string;
  /** The postal address of the operator, where one is published. */
  address?: string;
  /** The general contact address. */
  email: string;
  /** The address for data-subject requests (GDPR Art. 15-22). */
  dsarEmail?: string;
  /** Where the full provider information is published. */
  imprintUrl?: string;
}

/**
 * Read one environment value, trimmed, with an empty value treated as absent.
 *
 * An empty string is what a compose file writes for a variable it does not
 * set, and it must not become an empty name or an empty address.
 */
function readEnv(name: string): string | undefined {
  const value = process.env[name];
  if (typeof value !== 'string') return undefined;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : undefined;
}

/**
 * The operator of this deployment, or null when it declares none.
 *
 * Read at call time, not at module load: the pages render per request, and
 * the value belongs to the running container.
 */
export function operatorIdentity(): OperatorIdentity | null {
  const tradeName = readEnv('OPERATOR_NAME');
  const email = readEnv('OPERATOR_EMAIL');
  if (!tradeName || !email) return null;

  return {
    tradeName,
    email,
    address: readEnv('OPERATOR_ADDRESS'),
    person: readEnv('OPERATOR_PERSON'),
    dsarEmail: readEnv('OPERATOR_DSAR_EMAIL'),
    imprintUrl: readEnv('OPERATOR_IMPRINT_URL'),
  };
}

/**
 * The operator as one phrase: "Example Studio, operated by Example Person".
 *
 * The person is named where the deployment declares one; a deployment that
 * declares a trade name alone is named by the trade name alone.
 */
export function operatorPhrase(operator: OperatorIdentity): string {
  return operator.person
    ? `${operator.tradeName}, operated by ${operator.person}`
    : operator.tradeName;
}
