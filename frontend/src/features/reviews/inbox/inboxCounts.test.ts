import { expect, it } from "vitest";
import type { Inbox, InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import { waitingCount } from "./inboxCounts";

function review(changeSetId: string, setAside: boolean): InboxEntry {
  return {
    review: {
      changeSet: { changeSetId, title: `Fictional change ${changeSetId}`, state: "open", originThreadEntries: [] },
    },
    setAside,
    run: null,
  } as unknown as InboxEntry;
}

function result(source: string, setAside: boolean): KnowledgeInboxEntry {
  return {
    source,
    iri: "https://example.invalid/result",
    document: "fictional-doc@0123",
    statements: 3,
    by: "ada",
    recordedAt: "2026-11-04T21:00:00Z",
    newerPendingCount: 0,
    setAside,
    run: null,
  };
}

// Spec: WEB-1 (the orchestrator, 20 Dec): module C says which item the person set aside by settling the Run that
// decides it (the orchestrator's decision of 1 Dec, on Johannes's 13:15 words); the top bar counts the rest of what
// waits for them to decide, sent back to them and knowledge data to review, and decides nothing itself.
it("counts what waits for the person, leaving out what module C says they set aside", () => {
  const inbox: Inbox = {
    waitingForMe: [review("cs-1", true), review("cs-2", false)],
    sentBackToMe: [review("cs-3", true)],
    myOpenProposals: [review("cs-mine", false)],
    knowledgeData: { waitingForMe: [result("run-a#4", true), result("run-b#5", false)], myProposals: [] },
    runsWaitingForYou: new Set(),
  };
  expect(waitingCount(inbox)).toBe(2);
});
