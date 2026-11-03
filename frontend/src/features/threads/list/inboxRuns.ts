import type { Inbox } from "../../../api/content/reviewCollaborationApi";
import { waitingReviewStep } from "../../reviews/inbox/reviewAddress";

/**
 * The Runs the inbox's "Waiting for you" leads into: those whose open step decides a change set the person is asked to
 * decide or was sent back (run-frame P3; F108 "The sidebar IS the Inbox"). The Runs list doesn't show them a second time
 * (`threadSections`). The person's own open proposals, waiting on others, are a folded shelf, so their Runs stay listed.
 */
export function runsTheInboxLeadsInto(inbox: Inbox): ReadonlySet<string> {
  return new Set(
    [...inbox.waitingForMe, ...inbox.sentBackToMe].flatMap((entry) => {
      const step = waitingReviewStep(entry.review);
      return step === null ? [] : [step.threadId];
    }),
  );
}
