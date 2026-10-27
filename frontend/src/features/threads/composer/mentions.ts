import type { Mention } from "../../../api/threads/liveMessages";

/**
 * Mentions in a message being written (threads.md T-6, T-13): the agent, project members,
 * and Thread entries `<thread id>#<number>`. The server decides whether a message addresses
 * the agent (its text contains `[threads] agent_mention`, compared case-insensitively); the
 * composer mirrors that rule with the setting the Thread names (Q-64) to say what will happen.
 * What the composer suggests while typing is `suggestions.ts`.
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

export function addressesAgent(text: string, agentMention: string): boolean {
  return text.toLowerCase().includes(agentMention.toLowerCase());
}

/**
 * The mentions to send with `text`: the agent when the message goes to it ("Message to:
 * agent", F56) or names it, every picked member whose `@name` is still in the text, and
 * every entry reference, each once.
 */
export function mentionsOf(text: string, pickedMembers: readonly MemberCandidate[], agentMention: string, toAgent = false): Mention[] {
  const mentions: Mention[] = toAgent || addressesAgent(text, agentMention) ? [{ kind: "agent" }] : [];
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
