import { expect, it } from "vitest";
import type { Inbox, InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import { waitingCount } from "./inboxCounts";

function review(changeSetId: string, subject: string | null): InboxEntry {
  return {
    review: {
      changeSet: {
        changeSetId,
        title: `Fictional change ${changeSetId}`,
        state: "open",
        openedAt: "2026-11-04T20:00:00Z",
        originThreadEntries: [],
      },
      lastDecisionAt: null,
      reviewSubject: subject === null ? null : { threadId: subject, stepKey: "review" },
    },
  } as unknown as InboxEntry;
}

function result(source: string): KnowledgeInboxEntry {
  return {
    source,
    iri: "https://example.invalid/result",
    document: "fictional-doc@0123",
    statements: 3,
    by: "ada",
    recordedAt: "2026-11-04T21:00:00Z",
    newerPendingCount: 0,
  };
}

// Spec: the orchestrator, 1 Dec (PRV-121), on Johannes's 13:15 "not being able to settle them clutters the left
// sidebar": the top bar's count leaves out what a Run the person settled decides; a review no Run decides still counts.
it("counts what waits for the person, leaving out what their settled Runs decide", () => {
  const inbox: Inbox = {
    waitingForMe: [review("cs-1", "run-settled"), review("cs-2", "run-active"), review("cs-hand-made", null)],
    sentBackToMe: [review("cs-3", "run-settled")],
    myOpenProposals: [],
    knowledgeData: { waitingForMe: [result("run-settled#4"), result("run-active#5")], myProposals: [] },
  };
  expect(waitingCount(inbox)).toBe(6);
  expect(waitingCount(inbox, new Set(["run-settled"]))).toBe(3);
});
