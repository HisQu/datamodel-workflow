import type { Mention } from "../../../api/threads/liveMessages";

/**
 * Mentions in a message being written (threads.md T-6, T-13): the agent, project members,
 * and Thread entries `<thread id>#<number>`. Every message is to the agent (OW-01: the chat
 * is for working with it), so each one mentions it. What the composer suggests while typing
 * is `suggestions.ts`.
 */

export interface MemberCandidate {
  readonly userId: string;
  readonly displayName: string;
}

const ENTRY_REFERENCE = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}#[1-9][0-9]*/gi;

/** How a message names a member: the server learns who from the mention sent with it. */
export function memberMentionText(member: MemberCandidate): string {
  return `@${member.displayName}`;
}

/**
 * The mentions to send with `text`: the agent, every picked member whose `@name` is still in
 * the text, and every entry reference, each once.
 */
export function mentionsOf(text: string, pickedMembers: readonly MemberCandidate[]): Mention[] {
  const mentions: Mention[] = [{ kind: "agent" }];
  const users = new Set<string>();
  for (const member of pickedMembers) {
    if (!users.has(member.userId) && text.includes(memberMentionText(member))) {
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
