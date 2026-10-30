import type { Review } from "../../../api/content/reviewDecoders";
import type { DecisionRequestKind } from "../../../api/content/reviewsApi";
import type { BumpChoices } from "../../versions/merge/versionConfirmation";
import { mergeReady, type ReviewPageState } from "./reviewPageState";

/** What the caller can do on a review: decide on the head (R-1), merge it (R-2), or resubmit. */
export type DecisionAction = DecisionRequestKind | "merge" | "resubmit";

/** What the caller types when deciding. */
export interface DecisionInput {
  readonly comment: string;
  readonly note: string;
  /** For a merge: the change line the new version labels show (ADR-0033 D3). */
  readonly changeLine: string;
  /** For a merge: where the person changed DMW's proposed version bumps. */
  readonly bumps: BumpChoices;
}

/** Whether the caller curates a changed item and the change set still takes decisions. */
export function callerCanDecide(review: Review): boolean {
  const state = review.changeSet.state;
  return review.summary.callerCovered.length > 0 && (state === "open" || state === "sent_back");
}

/** The actions offered to the caller, in the order the decision bar shows them. */
export function offeredActions(review: Review, mayPropose: boolean): readonly DecisionAction[] {
  const state = review.changeSet.state;
  const actions: DecisionAction[] = [];
  if (state === "sent_back" && mayPropose) {
    actions.push("resubmit");
  }
  if (callerCanDecide(review)) {
    actions.push("request_changes", "approve");
  }
  if (state === "open" && review.summary.callerCovered.length > 0) {
    actions.push("merge");
  }
  if (callerCanDecide(review)) {
    actions.push("scrap");
  }
  return actions;
}

/** Request changes, scrap and merge say why (FR-VERSION-3); an approval may. */
export function commentRequired(action: DecisionAction): boolean {
  return action === "request_changes" || action === "scrap" || action === "merge";
}

/** Whether the action can be started now, before anything is typed. */
export function actionAvailable(action: DecisionAction, review: Review, state: ReviewPageState): boolean {
  switch (action) {
    case "approve":
    case "request_changes":
      return review.changeSet.state === "open";
    case "merge":
      return mergeReady(review, { ...state, acknowledged: true });
    case "scrap":
    case "resubmit":
      return true;
  }
}

/** Whether the action can be sent with what was typed: a needed comment, and for a merge the acknowledgement and its note. */
export function actionReady(action: DecisionAction, review: Review, state: ReviewPageState, input: DecisionInput): boolean {
  if (!actionAvailable(action, review, state)) {
    return false;
  }
  if (commentRequired(action) && input.comment.trim() === "") {
    return false;
  }
  if (action === "merge") {
    return mergeReady(review, state) && (!review.openFindings.needsAcknowledgement || input.note.trim() !== "");
  }
  return true;
}

/** A blocked head leads with send-back; an uncovered item I curate leads with approval before merge. */
export function primaryAction(actions: readonly DecisionAction[], review: Review, state: ReviewPageState): DecisionAction | null {
  if (review.mergeBlocks.blocked && actions.includes("request_changes") && actionAvailable("request_changes", review, state)) {
    return "request_changes";
  }
  const approvalNeeded = review.summary.uncovered.some((item) => review.summary.callerCovered.some((covered) => covered.kind === item.kind && covered.itemId === item.itemId));
  if (approvalNeeded && actions.includes("approve") && actionAvailable("approve", review, state)) {
    return "approve";
  }
  if (actions.includes("merge") && actionAvailable("merge", review, state)) {
    return "merge";
  }
  return actions.find((action) => action === "resubmit" || action === "approve") ?? null;
}
