/**
 * A first answer waiting for a new Thread (authoring-ui.md AU-2): "Ask the agent" starts a
 * Thread on a Workflow whose first step asks a person what to do, and the text it prepared
 * fills that answer once the Thread page shows it. Kept for this browser tab only; sending
 * the answer clears it.
 */
const KEY_PREFIX = "dmw.threads.firstMessage.";

export function keepFirstMessage(threadId: string, text: string): void {
  try {
    window.sessionStorage.setItem(KEY_PREFIX + threadId, text);
  } catch {
    // Storage blocked: the person writes the answer themselves.
  }
}

export function readFirstMessage(threadId: string): string | null {
  try {
    return window.sessionStorage.getItem(KEY_PREFIX + threadId);
  } catch {
    return null;
  }
}

export function clearFirstMessage(threadId: string): void {
  try {
    window.sessionStorage.removeItem(KEY_PREFIX + threadId);
  } catch {
    // Nothing kept, nothing to clear.
  }
}
