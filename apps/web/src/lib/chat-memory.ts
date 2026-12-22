/**
 * The conversation of this tab.
 *
 * It outlives a page load - a change of language, a look at a listing - and
 * ends with the tab, with "New conversation" and with a sign-out.
 */
const STORAGE_KEY = 'aire.chat';

export interface ChatMemory<Message> {
  messages: Message[];
  sessionId?: string;
}

export function readChat<Message>(): ChatMemory<Message> | null {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    const saved = raw ? (JSON.parse(raw) as ChatMemory<Message>) : null;
    return saved && Array.isArray(saved.messages) && saved.messages.length ? saved : null;
  } catch {
    return null;
  }
}

export function saveChat<Message>(memory: ChatMemory<Message>): void {
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(memory));
  } catch {
    // No storage, or a conversation too long for it: it lives on this page only.
  }
}

export function forgetChat(): void {
  try {
    window.sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Nothing was kept.
  }
}
