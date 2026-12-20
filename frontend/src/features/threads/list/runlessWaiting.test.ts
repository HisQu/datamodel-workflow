import { expect, it } from "vitest";
import type { Inbox, InboxEntry, KnowledgeInboxEntry } from "../../../api/content/reviewCollaborationApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { runlessProposals, runlessWaiting } from "./runlessWaiting";

// Spec: Johannes, 4 Nov 23:04 and 23:13: "the sidebar for all my concerns shoudl jsut be in sections for runs, one run is one
// thread like in t3 code, we don't dublicate jobs"; IM-THREADS: "Reviews waiting for you show in the sidebar's Input group".
// The orchestrator, 5 Nov 08:32, on two doubled rows on live: an item whose Run is listed is that Run's row; only what no Run
// row in view owns keeps a row of its own, and waiting work is never folded away (4 Nov 23:27). Fictional data.

function review(
  changeSetId: string,
  subject: string | null,
  {
    origins = [],
    state = "open",
    setAside = false,
    run = subject,
  }: { origins?: readonly string[]; state?: string; setAside?: boolean; run?: string | null } = {},
): InboxEntry {
  return {
    review: {
      changeSet: {
        changeSetId,
        title: `Fictional change ${changeSetId}`,
        state,
        openedAt: "2026-11-04T20:00:00Z",
        originThreadEntries: origins,
      },
      lastDecisionAt: null,
      reviewSubject: subject === null ? null : { threadId: subject, stepKey: "review" },
    },
    setAside,
    // The one Run module C says it waits in: by default the deciding one.
    run,
  } as unknown as InboxEntry;
}

function result(source: string, setAside = false): KnowledgeInboxEntry {
  return {
    source,
    iri: "https://example.invalid/result",
    document: "fictional-doc@0123",
    statements: 3,
    by: "ada",
    recordedAt: "2026-11-04T21:00:00Z",
    newerPendingCount: 0,
    setAside,
    run: source.split("#")[0] ?? source,
  };
}

function inbox(
  waiting: readonly InboxEntry[],
  knowledge: readonly KnowledgeInboxEntry[] = [],
  mine: readonly InboxEntry[] = [],
  sentBack: readonly InboxEntry[] = [],
): Inbox {
  return {
    waitingForMe: waiting,
    sentBackToMe: sentBack,
    myOpenProposals: mine,
    knowledgeData: { waitingForMe: knowledge, myProposals: [] },
    runsWaitingForYou: new Set(),
  };
}

it("lists nothing of its own for a review its deciding Run's row in view shows: the Run appears once", () => {
  expect(runlessWaiting(inbox([review("cs-1", "run-1")]), new Set(["run-1"]))).toEqual([]);
  // Spec: the orchestrator, 5 Nov 08:32 (Johannes's screenshot on live): a sent-back change set a listed Run proposed, and a
  // knowledge-data result a listed Run made, each showed a second row above their Runs' rows.
  // lists nothing of its own for a sent-back change set or a result whose Run's row is in view.
  {
    const items = runlessWaiting(
      inbox(
        [],
        [result("run-extract#12")],
        [],
        [review("cs-questions", null, { origins: ["run-model#40"], state: "sent_back", run: "run-model" })],
      ),
      new Set(["run-model", "run-extract"]),
    );
    expect(items).toEqual([]);
  }
  // Spec: P4: a follow-on MCP proposal retains its producing Run before a review subject is claimed.
  // leaves a linked proposal without a review subject to its producing Run's row.
  expect(
    runlessWaiting(inbox([review("second", null, { origins: ["run-1#7"], run: "run-1" })]), new Set(["run-1"])),
  ).toEqual([]);
});

// Spec: the orchestrator's rule of 20 Dec: an item is the row of the one Run module C says it waits in, never a second
// one. A batch's change set, made in many item Runs and waiting in none, is one row of its own that opens the review,
// though its item Runs are in view; a change set made in one Run and decided in another is only the deciding Run's.
it("leaves an item to the one Run it waits in, and keeps a batch's change set a row of its own", () => {
  const batch = review("cs-batch", null, { origins: ["run-item-1#3", "run-item-2#5"], run: null });
  const decidedElsewhere = review("cs-moved", "run-deciding", { origins: ["run-made#2"] });
  const inView = new Set(["run-item-1", "run-item-2", "run-made"]);
  expect(runlessWaiting(inbox([batch, decidedElsewhere]), inView).map((item) => [item.key, item.href])).toEqual([
    ["cs-batch", appPaths.review("cs-batch")],
    ["cs-moved", appPaths.threadStep("run-deciding", "review")],
  ]);
});

it("keeps a waiting item no Run row in view owns, as a row that opens the decision", () => {
  const items = runlessWaiting(
    inbox([review("cs-hand-made", null), review("cs-3", "run-elsewhere")], [result("run-elsewhere#4")]),
    new Set(),
  );
  expect(items.map((item) => [item.key, item.href])).toEqual([
    ["cs-hand-made", appPaths.review("cs-hand-made")],
    ["cs-3", appPaths.threadStep("run-elsewhere", "review")],
    ["run-elsewhere#4", appPaths.extraction("run-elsewhere", 4)],
  ]);
});

// Spec: Sol r1 S1 and the orchestrator, 4 Nov 23:27: a Run folded under Snoozed or Working is not in view, so what waits on
// it keeps its row, the one entrance to the decision. What module C says the person set aside, by settling the Run
// that decides it (Johannes, 1 Dec 13:15: "not being able to settle them clutters the left sidebar"), stays that
// Run's row's, under Settled; a review it only came from, decided by a Run not in view, is not set aside and keeps
// its row (Sol, 1 Dec).
it("keeps a row for what waits on a Run whose row is folded away, not for what module C says is set aside", () => {
  const items = runlessWaiting(
    inbox(
      [
        review("cs-working", "run-working"),
        review("cs-settled", "run-settled", { setAside: true }),
        review("cs-elsewhere", "run-unlisted", { origins: ["run-settled#3"] }),
      ],
      [result("run-snoozed#2"), result("run-settled#4", true)],
    ),
    new Set(["run-active"]),
  );
  expect(items.map((item) => item.key)).toEqual(["cs-working", "cs-elsewhere", "run-snoozed#2"]);
});

// Spec: the orchestrator's decision, 4 Nov 23:17 and 23:27: the person's own open proposals with no Run behind them go in
// a folded shelf, in the same row style, so nothing is lost; a proposal a listed Run made is that Run's row.
it("keeps the person's own proposal no listed Run made, and leaves one a listed Run made to its row", () => {
  const items = runlessProposals(
    inbox([], [], [review("cs-mine-by-hand", null), review("cs-mine-from-run", "run-1")]),
    new Set(["run-1"]),
  );
  expect(items.map((item) => [item.key, item.href])).toEqual([["cs-mine-by-hand", appPaths.review("cs-mine-by-hand")]]);
});
