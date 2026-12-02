import type { Inbox } from "../../../api/content/reviewCollaborationApi";
import { decidingRunOfResult, decidingRunOfReview } from "./inboxRuns";

/**
 * What waits for the person to answer (ADR-0031 D4): to decide, sent back to them, knowledge data to review. An item
 * whose deciding Run the person set aside (`setAside`: the Runs they settled) doesn't count: settling a Run means
 * "not now" (Johannes, 1 Dec 13:15: "not being able to settle them clutters the left sidebar"; the orchestrator's
 * provisional decision, 1 Dec). A new request of that Run brings it back, and it counts again.
 */
export function waitingCount(inbox: Inbox, setAside: ReadonlySet<string> = new Set()): number {
  const counted = (run: string | null) => run === null || !setAside.has(run);
  const reviews = [...inbox.waitingForMe, ...inbox.sentBackToMe].filter((entry) => counted(decidingRunOfReview(entry)));
  return reviews.length + inbox.knowledgeData.waitingForMe.filter((entry) => counted(decidingRunOfResult(entry))).length;
}

/** The person's own open proposals, waiting on others. */
export function myOpenCount(inbox: Inbox): number {
  return inbox.myOpenProposals.length + inbox.knowledgeData.myProposals.length;
}
