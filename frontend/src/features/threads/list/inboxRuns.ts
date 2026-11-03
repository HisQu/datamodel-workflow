import type { Inbox } from "../../../api/content/reviewCollaborationApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { waitingReviewStep } from "../../reviews";

/** The review steps the inbox's "Waiting for you" leads into, as step keys by Run. */
export type InboxSubjects = ReadonlyMap<string, ReadonlySet<string>>;

/**
 * The steps the inbox leads into: the deciding step of each change set the person is asked to decide or was sent back
 * (run-frame P3; F108 "The sidebar IS the Inbox"). The person's own open proposals, waiting on others, are a folded
 * shelf, so their Runs stay listed.
 */
export function inboxSubjects(inbox: Inbox): InboxSubjects {
  const byRun = new Map<string, Set<string>>();
  for (const entry of [...inbox.waitingForMe, ...inbox.sentBackToMe]) {
    const step = waitingReviewStep(entry.review);
    if (step !== null) byRun.set(step.threadId, (byRun.get(step.threadId) ?? new Set()).add(step.stepKey));
  }
  return byRun;
}

/**
 * Whether the inbox's row is this Run's entrance now: the Run waits at a review step the inbox lists (Sol r1 R1). A Run
 * that left that step, as a Workflow switch withdraws its request while the change set stays open, or an inbox read
 * from before the step was decided, keeps its own row.
 */
export function waitsOnTheInbox(summary: ThreadSummary, subjects: InboxSubjects): boolean {
  const step = summary.projection.open_human_step?.step_key;
  return step != null && (subjects.get(summary.threadId)?.has(step) ?? false);
}
