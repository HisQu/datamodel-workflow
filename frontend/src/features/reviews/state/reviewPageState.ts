import type { Review } from "../../../api/content/reviewDecoders";

/**
 * What the curator does on a review page before deciding, besides the marks the server
 * keeps (curation-ui.md CU-5): whether they acknowledge what is open, and whether the
 * technical details show. Tied to one head: a new head clears the acknowledgement,
 * because it was about content that changed (R-1).
 */
export interface ReviewPageState {
  readonly head: string | null;
  readonly acknowledged: boolean;
  readonly technical: boolean;
}

export type ReviewPageEvent =
  | { readonly type: "headLoaded"; readonly head: string }
  | { readonly type: "acknowledgementChanged"; readonly acknowledged: boolean }
  | { readonly type: "technicalToggled" };

export const INITIAL_REVIEW_PAGE_STATE: ReviewPageState = { head: null, acknowledged: false, technical: false };

export function reviewPageReducer(state: ReviewPageState, event: ReviewPageEvent): ReviewPageState {
  switch (event.type) {
    case "headLoaded":
      return event.head === state.head ? state : { ...state, head: event.head, acknowledged: false };
    case "acknowledgementChanged":
      return { ...state, acknowledged: event.acknowledged };
    case "technicalToggled":
      return { ...state, technical: !state.technical };
  }
}

/**
 * The decisions left before this head merges, as module B admits a merge (reviews.md R-1 to R-3, `content/reviews/rules.py`):
 * a block, fixed by sending the change back; the one confirmation that covers every open finding, open possible duplicates
 * included; and, while module B refuses the merge for missing approvals (its served `merge` action), each touched item
 * still waiting for another curator's approval: the viewer's own merge covers the rest, their routine work included.
 * Unmarked units are reading, not decisions (3 Dec, IM-DATA-MODEL; Johannes, 11:10: "do i need to go through 62 manually").
 */
export interface OpenMergeDecisions {
  readonly blocked: boolean;
  readonly confirmation: boolean;
  readonly approvals: number;
  readonly total: number;
}

export function openMergeDecisions(review: Review): OpenMergeDecisions {
  const key = (item: { readonly kind: string; readonly itemId: string }) => `${item.kind}:${item.itemId}`;
  const mine = new Set(review.summary.callerCovered.map(key));
  const waiting = review.actions.some((served) => served.action === "merge" && served.refusal === "approvals_missing");
  const approvals = waiting ? Math.max(1, review.summary.uncovered.filter((item) => !mine.has(key(item))).length) : 0;
  const blocked = review.mergeBlocks.blocked;
  const confirmation = review.openFindings.needsAcknowledgement;
  return { blocked, confirmation, approvals, total: (blocked ? 1 : 0) + (confirmation ? 1 : 0) + approvals };
}

/**
 * What to do now, the review's first sentence (3 Dec; Johannes, 11:08: "first: What to do here now"), from the decisions
 * left, in the order merge admission refuses: a block, then missing approvals, then the confirmation the merge form takes.
 */
export type NextStep = "blocked" | "confirm" | "approvals" | "merge";

export function nextStep(decisions: OpenMergeDecisions): NextStep {
  if (decisions.blocked) return "blocked";
  if (decisions.approvals > 0) return "approvals";
  return decisions.confirmation ? "confirm" : "merge";
}

/** Findings that stand in the way of a silent merge: conflicts, failing or missing checks,
 * questions the change brings that check nothing, open possible duplicates over the review threshold. */
export function blockingCount(review: Review): number {
  const open = review.openFindings;
  return (
    open.conflictFindingCount +
    open.failingCheckIds.length +
    open.notRunnableCheckIds.length +
    open.uncheckedQuestionIds.length +
    open.openCandidateCount +
    (open.checkRunMissing ? 1 : 0) +
    (open.conflictCheckMissing ? 1 : 0) +
    // Accepted results in conflict with the change (#247): read with the review, so not in the check's stored count.
    (review.conflictCheck?.dependents.filter((dependent) => dependent.level === "conflict").length ?? 0)
  );
}

/** Whether the merge button may be pressed: module B allows the caller's merge of the head shown, acknowledged if needed. */
export function mergeReady(review: Review, state: ReviewPageState): boolean {
  return (
    review.actions.some((served) => served.action === "merge" && served.refusal === null) &&
    state.head === review.head &&
    (!review.openFindings.needsAcknowledgement || state.acknowledged)
  );
}
