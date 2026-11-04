import { expect, it } from "vitest";
import type { Inbox, InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { runlessProposals, runlessWaiting } from "./runlessWaiting";

// Spec: Johannes, 4 Nov 23:04 and 23:13: "the sidebar for all my concerns shoudl jsut be in sections for runs, one run is one
// thread like in t3 code, we don't dublicate jobs"; IM-THREADS: "Reviews waiting for you show in the sidebar's Input group".
// The orchestrator's brief: a Run's own review is that Run's row; only a waiting item no listed Run belongs to keeps a row of
// its own. Fictional data only.

function review(changeSetId: string, subject: string | null, origins: readonly string[] = []): InboxEntry {
  return {
    review: {
      changeSet: { changeSetId, title: `Fictional change ${changeSetId}`, openedAt: "2026-11-04T20:00:00Z", originThreadEntries: origins },
      lastDecisionAt: null,
      reviewSubject: subject === null ? null : { threadId: subject },
    },
  } as unknown as InboxEntry;
}

function result(source: string): KnowledgeInboxEntry {
  return { source, iri: "https://example.invalid/result", document: "fictional-doc@0123", statements: 3, by: "ada", recordedAt: "2026-11-04T21:00:00Z", newerPendingCount: 0 };
}

function inbox(waiting: readonly InboxEntry[], knowledge: readonly KnowledgeInboxEntry[] = [], mine: readonly InboxEntry[] = []): Inbox {
  return { waitingForMe: waiting, sentBackToMe: [], myOpenProposals: mine, knowledgeData: { waitingForMe: knowledge, myProposals: [] } };
}

it("lists nothing of its own for what a listed Run waits on: the Run appears once, as its row", () => {
  const items = runlessWaiting(inbox([review("cs-1", "run-1"), review("cs-2", null, ["run-2#14"])], [result("run-1#9")]), new Set(["run-1", "run-2"]));
  expect(items).toEqual([]);
});

it("keeps a waiting item no listed Run belongs to, as a row that leads to it", () => {
  const items = runlessWaiting(inbox([review("cs-hand-made", null), review("cs-3", "run-elsewhere")], [result("run-elsewhere#4")]), new Set(["run-1"]));
  expect(items.map((item) => [item.key, item.href])).toEqual([
    ["cs-hand-made", appPaths.review("cs-hand-made")],
    ["cs-3", appPaths.review("cs-3")],
    ["run-elsewhere#4", appPaths.extraction("run-elsewhere", 4)],
  ]);
});

// Spec: the orchestrator's decision, 4 Nov 23:17 and 23:27: the person's own open proposals with no Run behind them go in
// a folded shelf, in the same row style, so nothing is lost; a proposal a listed Run made is that Run's row.
it("keeps the person's own proposal no listed Run made, and leaves one a listed Run made to its row", () => {
  const items = runlessProposals(inbox([], [], [review("cs-mine-by-hand", null), review("cs-mine-from-run", "run-1")]), new Set(["run-1"]));
  expect(items.map((item) => [item.key, item.href])).toEqual([["cs-mine-by-hand", appPaths.review("cs-mine-by-hand")]]);
});

// Spec: Sol's S1 on the sidebar and the orchestrator, 23:27: waiting work is always in view. A review or result of a Run
// folded under Settled or Snoozed keeps a row of its own, the one entrance to the decision; the sidebar passes only the
// Runs whose rows are in view (pinned or active).
it("keeps a row for what waits on a Run whose row is folded away", () => {
  const items = runlessWaiting(inbox([review("cs-settled", "run-settled")], [result("run-snoozed#2")]), new Set(["run-active"]));
  expect(items.map((item) => item.key)).toEqual(["cs-settled", "run-snoozed#2"]);
});
