import type { ReviewListEntry } from "../../../api/content/reviewDecoders";
import { appPaths } from "../../../shared/routing/appPaths";

/** Where a row opens: the Thread step that decides the change set, else its review address (ADR-0031 D4). */
export function reviewAddress(review: ReviewListEntry): string {
  const subject = review.reviewSubject;
  return subject === null ? appPaths.review(review.changeSet.changeSetId) : appPaths.threadStep(subject.threadId, subject.stepKey);
}
