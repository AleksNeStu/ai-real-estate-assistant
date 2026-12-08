/**
 * The one check for an e-mail address in the browser.
 *
 * The forms post to the lead pipeline, which stores the address. A form that
 * accepts "alex@" writes a row nobody can answer, so the check happens before
 * the POST rather than after it.
 *
 * The pattern is deliberately narrow: one local part, one domain, a dot in the
 * domain. It is a shape check, not a deliverability test - the deployment
 * sends the launch mail, and only the server can tell whether a mailbox
 * exists.
 */

const EMAIL_PATTERN = /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/;

/** Whether the address has the shape of an e-mail address. */
export function isValidEmail(value: string): boolean {
  return EMAIL_PATTERN.test(value.trim());
}

export { EMAIL_PATTERN };
