/**
 * A Thread version, `ThreadEntryRef` `<thread id>#<number>` (threads.md, Concepts): the path
 * up to that entry. Because the log only grows, it never changes, so it is what people copy
 * to cite a Thread (FR-THREAD-8, NFR-16).
 */
export interface ThreadEntryRef {
  readonly threadId: string;
  readonly number: number;
}

const ENTRY_SEPARATOR = "#";
/** An entry number as the server reads it (`_ENTRY_NUMBER_PATTERN`, `kernel/refs.py`). */
const ENTRY_NUMBER = /^[1-9][0-9]{0,17}$/;

export function formatThreadEntryRef(reference: ThreadEntryRef): string {
  return `${reference.threadId}${ENTRY_SEPARATOR}${String(reference.number)}`;
}

/**
 * An entry as the open Run shows it: that Run and the entry's number on its path. An entry a fork inherited is cited by
 * the fork too, so whoever reads the open Run may use the reference (threads.md T-13).
 */
export function entryReferenceIn(openThreadId: string, entry: { readonly number: number }): string {
  return formatThreadEntryRef({ threadId: openThreadId, number: entry.number });
}

/** Read `<thread id>#<number>`; `null` for anything else. The server checks the ID itself. */
export function parseThreadEntryRef(text: string): ThreadEntryRef | null {
  const parts = text.trim().split(ENTRY_SEPARATOR);
  if (parts.length !== 2) {
    return null;
  }
  const [threadId, numberText] = parts as [string, string];
  if (threadId === "" || /\s/.test(threadId) || !ENTRY_NUMBER.test(numberText)) {
    return null;
  }
  return { threadId, number: Number(numberText) };
}

/**
 * A recorded result, curated as knowledge data (`ResultKey` in the server's `kernel/refs.py`):
 * the entry that made it, `<thread id>#<number>`, then `/r<n>` for revision n a curator carried
 * it forward as; revision 0 for none.
 */
export interface ResultKey {
  readonly entry: ThreadEntryRef;
  readonly revision: number;
}

const REVISION_SEPARATOR = "/r";

/** The key of the result at its page's address: its Run and entry, and `?revision=` (none and 0: the result itself). */
export function resultKeyAt(threadId: string, entry: string, revision: string | null): string {
  const result = `${threadId}${ENTRY_SEPARATOR}${entry}`;
  return revision === null || revision === "0" ? result : `${result}${REVISION_SEPARATOR}${revision}`;
}

/** Read `<thread id>#<number>` or `<thread id>#<number>/r<n>`; `null` for anything else. */
export function parseResultKey(text: string): ResultKey | null {
  const [entryText = "", revisionText, ...rest] = text.trim().split(REVISION_SEPARATOR);
  const entry = parseThreadEntryRef(entryText);
  if (entry === null || rest.length > 0) return null;
  if (revisionText === undefined) return { entry, revision: 0 };
  return /^[1-9][0-9]*$/.test(revisionText) ? { entry, revision: Number(revisionText) } : null;
}
