import type { Inbox } from "../../../api/content/reviewCollaborationApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";

/** The open change sets the inbox's "Waiting for you" leads into, by ID. */
export type InboxSubjects = ReadonlySet<string>;

/**
 * The change sets the inbox leads into: each open one the person is asked to decide or was sent back (run-frame P3; F108
 * "The sidebar IS the Inbox"). The person's own open proposals, waiting on others, are a folded shelf, so their Runs stay
 * listed.
 */
export function inboxSubjects(inbox: Inbox): InboxSubjects {
  return new Set(
    [...inbox.waitingForMe, ...inbox.sentBackToMe].filter((entry) => entry.review.changeSet.state === "open").map((entry) => entry.review.changeSet.changeSetId),
  );
}

/**
 * Whether the inbox's row is this Run's entrance now: the Run's open person step decides a change set the inbox lists
 * (Sol r1 and r2, R1). The change set is the review's identity; a step key isn't, as another Workflow may use the same
 * key. A Run that left the review, as a Workflow switch withdraws its request while the change set stays open, or an
 * inbox read from before the step was decided, keeps its own row.
 */
export function waitsOnTheInbox(summary: ThreadSummary, subjects: InboxSubjects): boolean {
  const changeSet = summary.projection.open_human_step?.change_set_id;
  return changeSet != null && subjects.has(changeSet);
}
