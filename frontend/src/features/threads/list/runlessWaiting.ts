import type { Inbox, InboxEntry } from "../../../api/content/reviewCollaborationApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { proposalPath } from "../../knowledgeData";

/** A waiting item no listed Run belongs to: a row of its own in the sidebar, as a Run's row (`WaitingItemRow`). */
export interface RunlessItem {
  readonly key: string;
  /** A change set's title; `null` for a knowledge data result, named by its document. */
  readonly title: string | null;
  readonly document: string | null;
  readonly href: string;
  readonly at: string;
}

/**
 * What waits for the person and belongs to no Run the sidebar lists (IM-THREADS: reviews waiting for you show in the
 * sidebar's Input group; Johannes, 4 Nov 23:04: "one run is one thread like in t3 code, we don't dublicate jobs"). A
 * change set belongs to the Run whose step decides it, or to the Runs it came from; a result to the Run that made it.
 */
export function runlessWaiting(inbox: Inbox, listed: ReadonlySet<string>): readonly RunlessItem[] {
  const unlisted = (runs: readonly string[]) => !runs.some((run) => listed.has(run));
  const changeSets = [...inbox.waitingForMe, ...inbox.sentBackToMe]
    .filter((entry) => unlisted(runsOf(entry)))
    .map(({ review }) => ({ key: review.changeSet.changeSetId, title: review.changeSet.title, document: null, href: appPaths.review(review.changeSet.changeSetId), at: review.lastDecisionAt ?? review.changeSet.openedAt }));
  const results = inbox.knowledgeData.waitingForMe
    .filter((entry) => unlisted([runOf(entry.source)]))
    .map((entry) => ({ key: entry.source, title: null, document: entry.document, href: proposalPath(entry.source), at: entry.recordedAt }));
  return [...changeSets, ...results];
}

/** The Runs whose review or result waits for the person: never folded away under Shared (`threadSections`). */
export function runsWaitingForMe(inbox: Inbox): ReadonlySet<string> {
  const runs = [...inbox.waitingForMe, ...inbox.sentBackToMe].flatMap(runsOf);
  return new Set([...runs, ...inbox.knowledgeData.waitingForMe.map((entry) => runOf(entry.source))]);
}

function runsOf({ review }: InboxEntry): readonly string[] {
  const deciding = review.reviewSubject?.threadId;
  return [...(deciding === undefined ? [] : [deciding]), ...review.changeSet.originThreadEntries.map(runOf)];
}

/** The Run of a Thread entry reference, `<thread>#<entry>`. */
function runOf(entry: string): string {
  return entry.split("#")[0] ?? entry;
}
