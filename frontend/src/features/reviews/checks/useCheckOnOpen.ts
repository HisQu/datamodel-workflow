import { useEffect, useRef } from "react";
import type { Review } from "../../../api/content/reviewDecoders";
import { checkAgain } from "../../../api/content/reviewsApi";
import { useSubmission, type SubmissionState } from "../../../shared/state/useSubmission";
import { allows } from "../state/decisionRules";

/**
 * The review's own check of a head no check ran on (R-3; the orchestrator's decision of 8 Dec): whoever may check it
 * starts it by opening the review, once per head here, and the server runs a head at most once however many open it
 * (`once`). Its state: `submitting` while it runs; `failed` leaves "Check this version" to the person. A reader who may
 * not check starts nothing. A newer unchecked head that arrives while an older one is checked starts once that settles.
 */
export function useCheckOnOpen(review: Review, onChecked: () => void): SubmissionState {
  const { state, submit } = useSubmission();
  const changeSetId = review.changeSet.changeSetId;
  const wanted = review.openDecisions.nextStep === "check" && allows(review, "rerun_conflict_check");
  const head = review.head;
  const running = state.status === "submitting";
  const startedFor = useRef<string | null>(null);
  useEffect(() => {
    if (!wanted || running || startedFor.current === head) return;
    startedFor.current = head;
    submit(async () => {
      await checkAgain(changeSetId, { once: true });
      onChecked();
    });
  }, [wanted, running, head, changeSetId, submit, onChecked]);
  return state;
}
