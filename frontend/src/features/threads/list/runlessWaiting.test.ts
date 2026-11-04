import { expect, it } from "vitest";
import type { Inbox, InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { presenting, runlessProposals, runlessWaiting, runsWaitingForMe } from "./runlessWaiting";

// Spec: Johannes, 4 Nov 23:04 and 23:13: "the sidebar for all my concerns shoudl jsut be in sections for runs, one run is one
// thread like in t3 code, we don't dublicate jobs"; IM-THREADS: "Reviews waiting for you show in the sidebar's Input group".
// The orchestrator's decisions, 23:17 to 23:27: a Run's own review is that Run's row; what waits for the person and no Run
// row in view presents keeps a row of its own that opens the decision; waiting work is never folded away. Fictional data.

function review(changeSetId: string, subject: string | null, { origins = [], state = "open" }: { origins?: readonly string[]; state?: string } = {}): InboxEntry {
  return {
    review: {
      changeSet: { changeSetId, title: `Fictional change ${changeSetId}`, state, openedAt: "2026-11-04T20:00:00Z", originThreadEntries: origins },
      lastDecisionAt: null,
      reviewSubject: subject === null ? null : { threadId: subject, stepKey: "review" },
    },
  } as unknown as InboxEntry;
}

function result(source: string): KnowledgeInboxEntry {
  return { source, iri: "https://example.invalid/result", document: "fictional-doc@0123", statements: 3, by: "ada", recordedAt: "2026-11-04T21:00:00Z", newerPendingCount: 0 };
}

function inbox(waiting: readonly InboxEntry[], knowledge: readonly KnowledgeInboxEntry[] = [], mine: readonly InboxEntry[] = [], sentBack: readonly InboxEntry[] = []): Inbox {
  return { waitingForMe: waiting, sentBackToMe: sentBack, myOpenProposals: mine, knowledgeData: { waitingForMe: knowledge, myProposals: [] } };
}

it("lists nothing of its own for a review its Run's row in view presents: the Run appears once", () => {
  expect(runlessWaiting(inbox([review("cs-1", "run-1")]), new Set([presenting("run-1", "cs-1")]))).toEqual([]);
});

it("keeps a waiting item no Run row in view presents, as a row that opens the decision", () => {
  const items = runlessWaiting(inbox([review("cs-hand-made", null), review("cs-3", "run-elsewhere")], [result("run-elsewhere#4")]), new Set());
  expect(items.map((item) => [item.key, item.href])).toEqual([
    ["cs-hand-made", appPaths.review("cs-hand-made")],
    ["cs-3", appPaths.threadStep("run-elsewhere", "review")],
    ["run-elsewhere#4", appPaths.extraction("run-elsewhere", 4)],
  ]);
});

// Spec: Sol r1 S1 and the orchestrator, 23:27: a Run folded under Settled, Snoozed or Working is not in view, so what waits
// on it keeps its row, the one entrance to the decision.
it("keeps a row for what waits on a Run whose row is folded away", () => {
  const items = runlessWaiting(inbox([review("cs-settled", "run-settled")], [result("run-snoozed#2")]), new Set([presenting("run-active", "cs-other")]));
  expect(items.map((item) => item.key)).toEqual(["cs-settled", "run-snoozed#2"]);
});

// Spec: Sol r1 S2: provenance is no entrance. A change set a Run only made (its origin), a review sent back (its step is
// settled, so it stays at its review address) and a result keep their rows even when that Run's row is in view.
it("keeps a row for a provenance-only match, a sent-back review and a result", () => {
  const items = runlessWaiting(
    inbox([review("cs-made", null, { origins: ["run-1#14"] })], [result("run-1#9")], [], [review("cs-back", "run-1", { state: "sent_back" })]),
    new Set([presenting("run-1", "cs-other")]),
  );
  expect(items.map((item) => [item.key, item.href])).toEqual([
    ["cs-made", appPaths.review("cs-made")],
    ["cs-back", appPaths.review("cs-back")],
    ["run-1#9", appPaths.extraction("run-1", 9)],
  ]);
});

it("moves out of Shared only the Run whose waiting step decides a review for the person", () => {
  expect([...runsWaitingForMe(inbox([review("cs-1", "run-1"), review("cs-made", null, { origins: ["run-2#3"] })]))]).toEqual(["run-1"]);
});

// Spec: the orchestrator's decision, 4 Nov 23:17 and 23:27: the person's own open proposals with no Run behind them go in
// a folded shelf, in the same row style, so nothing is lost; a proposal a listed Run made is that Run's row.
it("keeps the person's own proposal no listed Run made, and leaves one a listed Run made to its row", () => {
  const items = runlessProposals(inbox([], [], [review("cs-mine-by-hand", null), review("cs-mine-from-run", "run-1")]), new Set(["run-1"]));
  expect(items.map((item) => [item.key, item.href])).toEqual([["cs-mine-by-hand", appPaths.review("cs-mine-by-hand")]]);
});
