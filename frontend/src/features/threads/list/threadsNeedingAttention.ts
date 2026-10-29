import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { listedStatusFacts, threadDisplayStatus, type ThreadDisplayStatus } from "../status/threadStatus";
import { inFrontOf, type ThreadSections } from "./threadSections";

/**
 * What the Threads page shows (design review item 6, "What needs you"): the Threads that
 * wait for a person ("Input" first, then a tool's "Pending approval"), failed, or are at work,
 * in that order. Within each
 * group the order is the sidebar's (`threadSections`, as T3 Code's), and what the person
 * snoozed or settled stays out, as it does in the sidebar's active list. Pure, so the
 * grouping is tested in one place.
 */
export const ATTENTION_STATUSES = ["input", "approval", "failed", "working"] as const satisfies readonly ThreadDisplayStatus[];

export type AttentionStatus = (typeof ATTENTION_STATUSES)[number];

export interface AttentionGroup {
  readonly status: AttentionStatus;
  /** In the sidebar's order: Pinned, then Active, then Working. */
  readonly threads: readonly ThreadSummary[];
}

/** The groups with at least one Thread. */
export function threadsNeedingAttention(sections: ThreadSections): readonly AttentionGroup[] {
  const shown = inFrontOf(sections).map((placed) => placed.summary);
  const statusOf = new Map(shown.map((thread) => [thread.threadId, threadDisplayStatus(listedStatusFacts(thread))]));
  return ATTENTION_STATUSES.map((status) => ({ status, threads: shown.filter((thread) => statusOf.get(thread.threadId) === status) })).filter(
    (group) => group.threads.length > 0,
  );
}
