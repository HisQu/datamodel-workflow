import type { Inbox, InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import { proposalPath } from "../../knowledgeData";
import { reviewAddress, waitingReviewStep } from "../../reviews";

/** A waiting item no shown Run row covers: a row of its own in the sidebar, as a Run's row (`WaitingItemRow`). */
export interface RunlessItem {
  readonly key: string;
  /** A change set's title; `null` for a knowledge data result, named by its document. */
  readonly title: string | null;
  readonly document: string | null;
  readonly href: string;
  readonly at: string;
}

/** A Run row in view that presents a change set: its open person step decides it (`presenting(run, changeSet)`). */
export function presenting(threadId: string, changeSetId: string): string {
  return `${threadId} ${changeSetId}`;
}

/**
 * What waits for the person and no Run row in view presents (IM-THREADS: reviews waiting for you show in the sidebar's
 * Input group; Johannes, 4 Nov 23:04: "one run is one thread like in t3 code, we don't dublicate jobs"). A review is that
 * Run's row only while the Run's row is in view (pinned or active) and its open step decides that change set
 * (`waitingReviewStep`); a Run folded away, a change set a Run only made, a review sent back and a result keep a row that
 * opens the decision (Sol r1 S1, S2).
 */
export function runlessWaiting(inbox: Inbox, presented: ReadonlySet<string>): readonly RunlessItem[] {
  const covered = (entry: InboxEntry) => {
    const step = waitingReviewStep(entry.review);
    return step !== null && presented.has(presenting(step.threadId, entry.review.changeSet.changeSetId));
  };
  return [...reviewItems([...inbox.waitingForMe, ...inbox.sentBackToMe].filter((entry) => !covered(entry))), ...resultItems(inbox.knowledgeData.waitingForMe)];
}

/** The person's own open proposals no listed Run made: a folded shelf, so nothing is lost (23:17, 23:27). */
export function runlessProposals(inbox: Inbox, listed: ReadonlySet<string>): readonly RunlessItem[] {
  const unlisted = (runs: readonly string[]) => !runs.some((run) => listed.has(run));
  return [
    ...reviewItems(inbox.myOpenProposals.filter((entry) => unlisted(madeBy(entry)))),
    ...resultItems(inbox.knowledgeData.myProposals.filter((entry) => unlisted([runOf(entry.source)]))),
  ];
}

/** The Runs whose waiting step decides a review for the person: never folded away under Shared (`threadSections`). */
export function runsWaitingForMe(inbox: Inbox): ReadonlySet<string> {
  return new Set([...inbox.waitingForMe, ...inbox.sentBackToMe].flatMap((entry) => waitingReviewStep(entry.review)?.threadId ?? []));
}

function reviewItems(entries: readonly InboxEntry[]): RunlessItem[] {
  return entries.map(({ review }) => ({ key: review.changeSet.changeSetId, title: review.changeSet.title, document: null, href: reviewAddress(review), at: review.lastDecisionAt ?? review.changeSet.openedAt }));
}

function resultItems(entries: readonly KnowledgeInboxEntry[]): RunlessItem[] {
  return entries.map((entry) => ({ key: entry.source, title: null, document: entry.document, href: proposalPath(entry.source), at: entry.recordedAt }));
}

/** The Runs a proposal came from: the Run whose step decides it, and those it was made in. */
function madeBy({ review }: InboxEntry): readonly string[] {
  return [...(review.reviewSubject === null ? [] : [review.reviewSubject.threadId]), ...review.changeSet.originThreadEntries.map(runOf)];
}

/** The Run of a Thread entry reference, `<thread>#<entry>`. */
function runOf(entry: string): string {
  return entry.split("#")[0] ?? entry;
}
