/**
 * Leave the page for another address with a full load.
 *
 * In a file of its own so a test can watch the address: a browser object that
 * navigates cannot be replaced in jsdom.
 */
export function leaveFor(url: string): void {
  window.location.assign(url);
}
