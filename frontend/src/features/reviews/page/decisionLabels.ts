import type { TFunction } from "i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { shortReference } from "../../../shared/references/shortReferences";
import type { DecisionAction } from "../state/decisionRules";

/** One name per action: on the decision bar and on the button that sends it. */
export const ACTION_LABEL_KEYS: Readonly<Record<DecisionAction, string>> = {
  approve: "reviews.decisions.actions.approve",
  request_changes: "reviews.decisions.actions.request_changes",
  scrap: "reviews.decisions.actions.scrap",
  merge: "reviews.merge.action",
  resubmit: "reviews.decisions.resubmit",
};

/** The approvals a merge rested on, as recorded. A merge without one says nothing more: it was the merging curator's
 * own approval (R-2), as the Context says "approved by you" (8 Dec walk: "without a separate approval" read as a contradiction). */
export function mergeApprovalText(
  approvers: readonly string[],
  nameOf: (userId: string) => string,
  t: TFunction,
  language: string | undefined,
): string {
  const names = new Intl.ListFormat(language, { type: "conjunction" }).format(approvers.map(nameOf));
  return t("reviews.decisions.mergeApprovals.by", { names });
}

/** A changed item's name; its short ID if the review doesn't list it. */
export function changedItemName(review: Review, itemId: string): string {
  return review.items.find((item) => item.itemId === itemId)?.name ?? shortReference("itemId", itemId);
}
