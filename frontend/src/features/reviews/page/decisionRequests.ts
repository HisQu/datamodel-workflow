import type { Review } from "../../../api/content/reviewDecoders";
import { decideOnReview, mergeReview, resubmitChangeSet } from "../../../api/content/reviewsApi";
import type { VersionPlan } from "../../../api/content/versionDecoders";
import { confirmedBumps } from "../../versions";
import type { DecisionAction, DecisionInput } from "../state/decisionRules";

/** The request each action sends, on the head the caller saw. */
export function sendDecision(
  action: DecisionAction,
  review: Review,
  input: DecisionInput,
  plan: VersionPlan | null,
  defaults: { readonly resubmitReason: string; readonly mergeReason: string },
): Promise<unknown> {
  const changeSetId = review.changeSet.changeSetId;
  const comment = input.comment.trim();
  switch (action) {
    case "merge":
      return mergeReview(changeSetId, {
        reviewedHead: review.head,
        // The person's own reason where they give one, else that it merged as proposed (FR-VERSION-3 records a reason);
        // never a default that states who approved.
        reason: comment || defaults.mergeReason,
        acknowledgement:
          !review.mergeBlocks.blocked && review.openFindings.needsAcknowledgement
            ? {
                checkRunId: review.checks?.checkRunId ?? null,
                conflictCheckId: review.conflictCheck?.conflictCheckId ?? null,
                note: input.note.trim(),
              }
            : null,
        changeLine: input.changeLine.trim(),
        // Only a plan for the head shown is confirmed; the server refuses a stale head anyway.
        ...(plan !== null && plan.head === review.head
          ? confirmedBumps(plan, input.bumps)
          : { versionBump: null, itemBumps: {} }),
      });
    case "resubmit":
      return resubmitChangeSet(changeSetId, comment || defaults.resubmitReason);
    case "approve":
    case "request_changes":
    case "scrap":
      return decideOnReview(changeSetId, { kind: action, reviewedHead: review.head, comment });
  }
}
