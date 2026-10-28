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

/** A tool version picked into the message: the agent's turn may run it (W2-6). */
export interface PickedTool {
  readonly reference: string;
  readonly name: string;
}

/**
 * The mentions to send with `text`: the agent, every picked member whose `@name` is still in
 * the text, every entry reference, and every picked tool whose reference is still in the
 * text, each once.
 */
export function mentionsOf(text: string, pickedMembers: readonly MemberCandidate[], pickedTools: readonly PickedTool[] = []): Mention[] {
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
  for (const reference of new Set(toolsStillIn(text, pickedTools).map((tool) => tool.reference))) {
    mentions.push({ kind: "tool", tool: reference });
  }
  return mentions;
}

/** The picked tools whose reference the text still holds, each once. */
export function toolsStillIn(text: string, pickedTools: readonly PickedTool[]): PickedTool[] {
  const seen = new Set<string>();
  return pickedTools.filter((tool) => {
    if (seen.has(tool.reference) || !text.includes(tool.reference)) return false;
    seen.add(tool.reference);
    return true;
  });
}
