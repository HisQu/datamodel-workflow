import type { Mention } from "../../../api/threads/liveMessages";

/**
 * Mentions in a message being written (threads.md T-6, T-13): the agent, project members,
 * and Thread entries `<thread id>#<number>`. The server decides whether a message addresses
 * the agent (its text contains `[threads] agent_mention`, compared case-insensitively); the
 * composer mirrors that rule with the setting the Thread names (Q-64) to say what will happen.
 */

export interface MemberCandidate {
  readonly userId: string;
  readonly displayName: string;
}

export type MentionCandidate = { readonly kind: "agent"; readonly mention: string } | ({ readonly kind: "user" } & MemberCandidate);

/** The `@word` being typed right before the caret: what to complete. */
export interface MentionQuery {
  /** Index of the `@`. */
  readonly start: number;
  /** The text after `@` up to the caret. */
  readonly query: string;
}

const ENTRY_REFERENCE = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}#[1-9][0-9]*/gi;
const MAXIMUM_QUERY_LENGTH = 40;

export function addressesAgent(text: string, agentMention: string): boolean {
  return text.toLowerCase().includes(agentMention.toLowerCase());
}

/** The mention being typed at `caret`, if the caret ends an `@word` that starts a word. */
export function mentionQueryAt(text: string, caret: number): MentionQuery | null {
  const before = text.slice(0, caret);
  const at = before.lastIndexOf("@");
  if (at === -1) {
    return null;
  }
  const query = before.slice(at + 1);
  const startsWord = at === 0 || /\s/.test(before.charAt(at - 1));
  if (!startsWord || /\s/.test(query) || query.length > MAXIMUM_QUERY_LENGTH) {
    return null;
  }
  return { start: at, query };
}

/**
 * Candidates whose name, or a word of it, starts with the query; the agent first, when its
 * mention is an `@word` too.
 */
export function matchingCandidates(query: string, members: readonly MemberCandidate[], agentMention: string): MentionCandidate[] {
  const wanted = query.toLowerCase();
  const startsWithQuery = (name: string) =>
    name.toLowerCase().startsWith(wanted) || name.toLowerCase().split(/\s+/).some((word) => word.startsWith(wanted));
  const agentWord = agentMention.startsWith("@") ? agentMention.slice(1).toLowerCase() : null;
  const agent: MentionCandidate[] = agentWord?.startsWith(wanted) ? [{ kind: "agent", mention: agentMention }] : [];
  return [...agent, ...members.filter((member) => startsWithQuery(member.displayName)).map((member) => ({ kind: "user" as const, ...member }))];
}

export function mentionText(candidate: MentionCandidate): string {
  return candidate.kind === "agent" ? candidate.mention : `@${candidate.displayName}`;
}

/** Replace the query with the chosen mention and a space; returns the text and the caret. */
export function insertMention(text: string, query: MentionQuery, caret: number, candidate: MentionCandidate): { text: string; caret: number } {
  const inserted = `${mentionText(candidate)} `;
  return { text: text.slice(0, query.start) + inserted + text.slice(caret), caret: query.start + inserted.length };
}

/**
 * The mentions to send with `text`: the agent when addressed, every picked member whose
 * `@name` is still in the text, and every entry reference, each once.
 */
export function mentionsOf(text: string, pickedMembers: readonly MemberCandidate[], agentMention: string): Mention[] {
  const mentions: Mention[] = addressesAgent(text, agentMention) ? [{ kind: "agent" }] : [];
  const users = new Set<string>();
  for (const member of pickedMembers) {
    if (!users.has(member.userId) && text.includes(`@${member.displayName}`)) {
      users.add(member.userId);
      mentions.push({ kind: "user", user_id: member.userId });
    }
  }
  const entries = new Set((text.match(ENTRY_REFERENCE) ?? []).map((reference) => reference.toLowerCase()));
  for (const entry of entries) {
    mentions.push({ kind: "entry", entry });
  }
  return mentions;
}
