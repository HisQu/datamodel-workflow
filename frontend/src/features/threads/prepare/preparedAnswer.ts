/**
 * What a preparation keeps for this browser tab only, so a reload keeps it and an address
 * copied elsewhere carries none of it:
 * - a form's unsaved draft (F37, AU-2), under the preparation's request key: the address names
 *   only that key, so a long draft never makes the address too long to load;
 * - the way the person chose to make or edit the item (F37), under the same key: a form left for
 *   the agent and opened again, in this work tab or another, is by hand again;
 * - a prepared first answer waiting for its Thread (SB-13, F37): a Thread about an item, started
 *   on a Workflow whose first step asks a person, gets the text the preparation view held as
 *   that step's answer, ready to send, until the person step sends it.
 */
const ANSWER_PREFIX = "dmw.threads.preparedAnswer.";
const DRAFT_PREFIX = "dmw.threads.preparedDraft.";
const WAY_PREFIX = "dmw.threads.preparedWay.";

function keep(key: string, text: string): void {
  try {
    window.sessionStorage.setItem(key, text);
  } catch {
    // Storage blocked or full: the person writes it themselves.
  }
}

function read(key: string): string | null {
  try {
    return window.sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

export function keepPreparedAnswer(threadId: string, text: string): void {
  keep(ANSWER_PREFIX + threadId, text);
}

export function readPreparedAnswer(threadId: string): string | null {
  return read(ANSWER_PREFIX + threadId);
}

export function clearPreparedAnswer(threadId: string): void {
  try {
    window.sessionStorage.removeItem(ANSWER_PREFIX + threadId);
  } catch {
    // Nothing kept, nothing to clear.
  }
}

export function keepPreparedDraft(requestKey: string, draft: unknown): void {
  keep(DRAFT_PREFIX + requestKey, JSON.stringify(draft));
}

export function keepPreparedWay(requestKey: string, way: string): void {
  keep(WAY_PREFIX + requestKey, way);
}

/** The way the person chose in this preparation, or `null` before a choice. */
export function readPreparedWay(requestKey: string): string | null {
  return read(WAY_PREFIX + requestKey);
}

/** The draft kept for this preparation, or `undefined` when this tab holds none. */
export function readPreparedDraft(requestKey: string): unknown {
  const text = read(DRAFT_PREFIX + requestKey);
  if (text === null) return undefined;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return undefined;
  }
}
