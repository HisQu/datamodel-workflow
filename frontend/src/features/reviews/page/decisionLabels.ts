import type { DecisionAction } from "../state/decisionRules";

/** One name per action: on the decision bar and on the button that sends it. */
export const ACTION_LABEL_KEYS: Readonly<Record<DecisionAction, string>> = {
  approve: "reviews.decisions.actions.approve",
  request_changes: "reviews.decisions.actions.request_changes",
  scrap: "reviews.decisions.actions.scrap",
  merge: "reviews.merge.action",
  resubmit: "reviews.decisions.resubmit",
};
