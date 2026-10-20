import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { listedStatusFacts, threadDisplayStatus, type ThreadDisplayStatus } from "../status/threadStatus";

/**
 * What the Threads page shows (design review item 6, "What needs you"): the Threads that
 * wait for a person, failed, or are at work, in that order. The sidebar lists every Thread,
 * so the page doesn't repeat the full list. Pure, so the grouping is tested in one place.
 */
export const ATTENTION_STATUSES = ["waitingForHuman", "failed", "working"] as const satisfies readonly ThreadDisplayStatus[];

export type AttentionStatus = (typeof ATTENTION_STATUSES)[number];

export interface AttentionGroup {
  readonly status: AttentionStatus;
  /** In the list's order: most recently active first. */
  readonly threads: readonly ThreadSummary[];
}

/** The groups with at least one Thread. */
export function threadsNeedingAttention(threads: readonly ThreadSummary[]): readonly AttentionGroup[] {
  const statusOf = new Map(threads.map((thread) => [thread.threadId, threadDisplayStatus(listedStatusFacts(thread))]));
  return ATTENTION_STATUSES.map((status) => ({ status, threads: threads.filter((thread) => statusOf.get(thread.threadId) === status) })).filter(
    (group) => group.threads.length > 0,
  );
}
