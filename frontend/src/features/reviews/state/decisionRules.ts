import type { ReviewAction, ReviewActionName } from "../../../api/content/reviewActions";
import type { Review } from "../../../api/content/reviewDecoders";
import type { BumpChoices } from "../../versions/merge/versionConfirmation";
import { mergeReady, type ReviewPageState } from "./reviewPageState";

/** What the decision bar offers: decide on the head (R-1), merge it (R-2), or resubmit. */
export type DecisionAction = Extract<ReviewActionName, "approve" | "request_changes" | "scrap" | "merge" | "resubmit">;

/** What the caller types when deciding. */
export interface DecisionInput {
  readonly comment: string;
  readonly note: string;
  /** For a merge: the change line the new version labels show (ADR-0033 D3). */
  readonly changeLine: string;
  /** For a merge: where the person changed DMW's proposed version bumps. */
  readonly bumps: BumpChoices;
}

const BAR_ORDER: readonly DecisionAction[] = ["resubmit", "request_changes", "approve", "merge", "scrap"];

/** Module B's decision on the action for the caller; `undefined` when it isn't served. */
export function servedAction(review: Review, action: ReviewActionName): ReviewAction | undefined {
  return review.actions.find((served) => served.action === action);
}

/** Whether module B allows the caller the action now, decided on the change set's own project. */
export function allows(review: Review, action: ReviewActionName): boolean {
  return servedAction(review, action)?.refusal === null;
}

/**
 * The actions the bar shows, in its order: those the caller may take, and those that wait for something first
 * (P-B: unavailable, with why). One the change set's state refuses isn't shown; one refused for who the caller is
 * isn't either, and "curates none" is said once, under the bar (`curatesNone`). Approve shows only where the merge
 * waits for another person's approval and the caller's counts for something; where the caller may merge alone, an
 * approval adds nothing. Send back isn't offered on the `viewer`'s own change written by hand, which would go back to
 * them; a change an agent proposed in a Run goes back to that agent (14 Dec, the owner used it).
 */
export function offeredActions(review: Review, viewer: string | null = null): readonly DecisionAction[] {
  const approvalCounts =
    servedAction(review, "merge")?.refusal === "approvals_missing" && review.summary.callerCovered.length > 0;
  const ownByHand =
    viewer !== null && review.changeSet.openedBy === viewer && review.changeSet.originThreadEntries.length === 0;
  return BAR_ORDER.filter((action) => {
    if ((action === "approve" && !approvalCounts) || (action === "request_changes" && ownByHand)) return false;
    const served = servedAction(review, action);
    return served !== undefined && (served.refusal === null || served.concern === "prerequisite");
  });
}

/** Whether the Run step that decides the change set takes no decision now; a merge of nothing is refused as that. */
export function stepTakesNoDecision(review: Review): boolean {
  return (["approve", "request_changes", "scrap"] as const).every(
    (action) => servedAction(review, action)?.refusal === "step_not_answerable",
  );
}

/** Whether the server refuses the caller a decision because they curate none of the changed items. */
export function curatesNone(review: Review): boolean {
  // An author merging their own routine work (F-A) decides by merging, though they curate none.
  return (
    review.actions.some((served) => served.refusal === "curates_none") &&
    servedAction(review, "merge")?.refusal === "curates_none"
  );
}

/** Request changes, scrap and merge say why (FR-VERSION-3); an approval may. */
export function commentRequired(action: DecisionAction): boolean {
  // A merge's reason is optional: where nothing stops it, one click merges (frictionless by default, 14 Dec); open
  // findings ask for the acknowledgement's note instead (`actionReady`).
  return action === "request_changes" || action === "scrap";
}

/** Whether the action can be started now, before anything is typed. */
export function actionAvailable(action: DecisionAction, review: Review, state: ReviewPageState): boolean {
  if (action === "merge") {
    return mergeReady(review, { ...state, acknowledged: true });
  }
  return allows(review, action);
}

/** Whether the action can be sent with what was typed: a needed comment, and for a merge the acknowledgement and its note. */
export function actionReady(
  action: DecisionAction,
  review: Review,
  state: ReviewPageState,
  input: DecisionInput,
): boolean {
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

/** The action that settles each next step module B serves; merge's form takes the one confirmation. An unchecked
 * version is settled by "Check this version" beside the block, which is no decision (R-3). */
const LEADS: Readonly<Record<Review["openDecisions"]["nextStep"], DecisionAction | null>> = {
  check: null,
  blocked: "request_changes",
  approvals: "approve",
  confirm: "merge",
  merge: "merge",
};

/**
 * The action that settles the next decision merge admission leaves, module B's next step (`open_decisions`; Johannes,
 * 4 Nov 19:22: "he didn't get guided clearly"; 3 Dec 11:10: "do i need to go through 62 manually"). Unmarked units decide
 * nothing, so they lead nowhere; where the leading action isn't the viewer's, a sent-back change leads with resubmit.
 */
export function primaryAction(
  actions: readonly DecisionAction[],
  review: Review,
  state: ReviewPageState,
): DecisionAction | null {
  const leading = LEADS[review.openDecisions.nextStep];
  if (leading === null) return null;
  if (actions.includes(leading) && actionAvailable(leading, review, state)) {
    return leading;
  }
  return actions.find((action) => action === "resubmit" || action === "approve") ?? null;
}
