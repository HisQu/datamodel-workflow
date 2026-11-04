import type { Inbox, InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { proposalPath } from "../../knowledgeData";

/** A waiting item no shown Run row covers: a row of its own in the sidebar, as a Run's row (`WaitingItemRow`). */
export interface RunlessItem {
  readonly key: string;
  /** A change set's title; `null` for a knowledge data result, named by its document. */
  readonly title: string | null;
  readonly document: string | null;
  readonly href: string;
  readonly at: string;
}

/**
 * What waits for the person and no shown Run row covers (IM-THREADS: reviews waiting for you show in the sidebar's Input
 * group; Johannes, 4 Nov 23:04: "one run is one thread like in t3 code, we don't dublicate jobs"). `shown`: the Runs whose
 * rows are in view, pinned or active; a Run folded under Snoozed or Settled leaves its waiting review or result a row of
 * its own, the one entrance to the decision. A change set belongs to the Run whose step decides it, or to the Runs it came
 * from; a result to the Run that made it.
 */
export function runlessWaiting(inbox: Inbox, shown: ReadonlySet<string>): readonly RunlessItem[] {
  return itemsWithout([...inbox.waitingForMe, ...inbox.sentBackToMe], inbox.knowledgeData.waitingForMe, shown);
}

/** The person's own open proposals no listed Run made: a folded shelf, so nothing is lost (23:17, 23:27). */
export function runlessProposals(inbox: Inbox, listed: ReadonlySet<string>): readonly RunlessItem[] {
  return itemsWithout(inbox.myOpenProposals, inbox.knowledgeData.myProposals, listed);
}

/** The Runs whose review or result waits for the person: never folded away under Shared (`threadSections`). */
export function runsWaitingForMe(inbox: Inbox): ReadonlySet<string> {
  const runs = [...inbox.waitingForMe, ...inbox.sentBackToMe].flatMap(runsOf);
  return new Set([...runs, ...inbox.knowledgeData.waitingForMe.map((entry) => runOf(entry.source))]);
}

function itemsWithout(reviews: readonly InboxEntry[], results: readonly KnowledgeInboxEntry[], runs: ReadonlySet<string>): readonly RunlessItem[] {
  const uncovered = (owners: readonly string[]) => !owners.some((run) => runs.has(run));
  const changeSets = reviews
    .filter((entry) => uncovered(runsOf(entry)))
    .map(({ review }) => ({ key: review.changeSet.changeSetId, title: review.changeSet.title, document: null, href: appPaths.review(review.changeSet.changeSetId), at: review.lastDecisionAt ?? review.changeSet.openedAt }));
  const made = results
    .filter((entry) => uncovered([runOf(entry.source)]))
    .map((entry) => ({ key: entry.source, title: null, document: entry.document, href: proposalPath(entry.source), at: entry.recordedAt }));
  return [...changeSets, ...made];
}

function runsOf({ review }: InboxEntry): readonly string[] {
  const deciding = review.reviewSubject?.threadId;
  return [...(deciding === undefined ? [] : [deciding]), ...review.changeSet.originThreadEntries.map(runOf)];
}

/** The Run of a Thread entry reference, `<thread>#<entry>`. */
function runOf(entry: string): string {
  return entry.split("#")[0] ?? entry;
}
