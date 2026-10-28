import type { EntryMention } from "../../../api/threads/liveMessages";

/**
 * The Thread entries `<thread id>#<number>` a message being written refers to (threads.md
 * T-13), sent with it so the server checks them. A message is always to the agent and names
 * no people (F70): people take part through the Workflow's person steps. What the composer
 * suggests while typing is `suggestions.ts`.
 */

const ENTRY_REFERENCE = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}#[1-9][0-9]*/gi;

/** Every entry reference in `text`, each once. */
export function mentionsOf(text: string): EntryMention[] {
  const entries = new Set((text.match(ENTRY_REFERENCE) ?? []).map((reference) => reference.toLowerCase()));
  return [...entries].map((entry) => ({ kind: "entry", entry }));
}
