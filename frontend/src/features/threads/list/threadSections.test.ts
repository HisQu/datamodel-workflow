import { expect, it } from "vitest";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import type { InboxSubjects } from "./inboxRuns";
import { THREAD_SECTIONS, threadSections } from "./threadSections";

const NOW = Date.parse("2026-10-27T12:00:00Z");

const thread = (threadId: string, facts: Partial<ThreadSummary> = {}): ThreadSummary => ({
  threadId,
  projectId: "project",
  title: `Fictional ${threadId}`,
  parent: null,
  state: "live",
  host: "ada",
  createdAt: "2026-10-01T09:00:00Z", latestTurnRequestedAt: null, latestTurnFinishedAt: null, latestPersonWrittenAt: null,
  lastEntryNumber: 3,
  lastEntryAt: "2026-10-01T09:00:00Z",
  attachedConnector: null,
  projection: { revision: 1, through_entry: 1, display_status: "saved" },
  canSettleOrSnooze: true,
  subject: null,
  ...facts,
});
const placement = (threadId: string, facts: Partial<ThreadPlacement>): ThreadPlacement => ({
  threadId, state: "active", pinnedAt: null, pinRank: null, settledAt: null, snoozedAt: null, snoozedUntil: null, wokeAt: null, returnedAt: null, ...facts,
});
const sectionsOf = (threads: readonly ThreadSummary[], placements: readonly ThreadPlacement[], inInbox: InboxSubjects = new Map()) => {
  const sections = threadSections(threads, new Map(placements.map((one) => [one.threadId, one])), NOW, "ada", inInbox);
  return Object.fromEntries(THREAD_SECTIONS.map((section) => [section, sections[section].map((placed) => placed.summary.threadId)]));
};

// Spec: F44 with Johannes (27 Oct): T3 Code's sidebar — Pinned, Active, Working, Snoozed, Settled; snoozed and settled outrank a pin.
it("puts each Thread in the first section that fits, as T3 Code does", () => {
  expect(
    sectionsOf(
      [
        thread("pinned"),
        thread("pinned-snoozed"),
        thread("idle"),
        thread("working", { projection: { revision: 2, through_entry: 1, display_status: "working" } }),
        thread("pinned-working", { projection: { revision: 2, through_entry: 1, display_status: "working" } }),
        thread("snoozed"),
        thread("settled"),
        thread("woke"),
      ],
      [
        placement("pinned", { pinnedAt: "2026-10-26T09:00:00Z" }),
        placement("pinned-snoozed", { state: "snoozed", pinnedAt: "2026-10-26T09:00:00Z", snoozedAt: "2026-10-27T10:00:00Z", snoozedUntil: "2026-10-28T09:00:00Z" }),
        placement("pinned-working", { pinnedAt: "2026-10-26T09:00:00Z" }),
        placement("snoozed", { state: "snoozed", snoozedAt: "2026-10-27T10:00:00Z", snoozedUntil: "2026-10-27T18:00:00Z" }),
        placement("settled", { state: "settled", settledAt: "2026-10-27T10:00:00Z" }),
        placement("woke", { state: "woke", snoozedAt: "2026-10-27T10:00:00Z", snoozedUntil: "2026-10-28T09:00:00Z", wokeAt: "2026-10-27T11:00:00Z" }),
      ],
    ),
  ).toEqual({
    pinned: ["pinned", "pinned-working"],
    active: ["woke", "idle"],
    working: ["working"],
    shared: [],
    snoozed: ["snoozed", "pinned-snoozed"],
    settled: ["settled"],
  });
});

// Spec: F44, T3 Code's orders: active by latest activity, a return or a wake counting; pins newest Thread first; snoozes soonest first; settled newest settle first.
it("orders each section as T3 Code does", () => {
  expect(
    sectionsOf(
      [
        thread("old-but-returned"),
        thread("busy-yesterday", { latestTurnRequestedAt: "2026-10-26T12:00:00Z" }),
        thread("new", { createdAt: "2026-10-25T09:00:00Z", lastEntryAt: "2026-10-25T09:00:00Z" }),
        thread("pin-old"),
        thread("pin-new", { createdAt: "2026-10-20T09:00:00Z" }),
        thread("wakes-late"),
        thread("wakes-soon"),
        thread("settled-first"),
        thread("settled-last"),
      ],
      [
        placement("old-but-returned", { returnedAt: "2026-10-27T11:00:00Z" }),
        placement("pin-old", { pinnedAt: "2026-10-27T09:00:00Z" }),
        placement("pin-new", { pinnedAt: "2026-10-20T09:00:00Z" }),
        placement("wakes-late", { state: "snoozed", snoozedAt: "2026-10-27T10:00:00Z", snoozedUntil: "2026-10-29T09:00:00Z" }),
        placement("wakes-soon", { state: "snoozed", snoozedAt: "2026-10-27T10:00:00Z", snoozedUntil: "2026-10-27T18:00:00Z" }),
        placement("settled-first", { state: "settled", settledAt: "2026-10-20T10:00:00Z" }),
        placement("settled-last", { state: "settled", settledAt: "2026-10-27T10:00:00Z" }),
      ],
    ),
  ).toEqual({
    pinned: ["pin-new", "pin-old"],
    active: ["old-but-returned", "busy-yesterday", "new"],
    working: [],
    shared: [],
    snoozed: ["wakes-soon", "wakes-late"],
    settled: ["settled-last", "settled-first"],
  });
});

// Spec: F44 with Sol S3: T3 Code counts runs and returns for Active, and what a person wrote for Working; any other entry moves nothing.
it("orders by turns and what people wrote, not by any newer entry", () => {
  expect(
    sectionsOf(
      [
        thread("a", { latestTurnRequestedAt: "2026-10-27T10:00:00Z", lastEntryAt: "2026-10-27T12:00:00Z" }),
        thread("b", { latestTurnRequestedAt: "2026-10-27T11:00:00Z", lastEntryAt: "2026-10-27T11:00:00Z" }),
        thread("w1", { projection: { revision: 2, through_entry: 1, display_status: "working" }, latestPersonWrittenAt: "2026-10-27T09:00:00Z", latestTurnRequestedAt: "2026-10-27T11:30:00Z" }),
        thread("w2", { projection: { revision: 2, through_entry: 1, display_status: "working" }, latestPersonWrittenAt: "2026-10-27T10:00:00Z" }),
      ],
      [],
    ),
  ).toMatchObject({ active: ["b", "a"], working: ["w2", "w1"] });
});

// Spec: F109, Johannes (29 Oct): "Just because a thread was shared to us does not mean we can't do that through showing it in a category on the left. Just like settled is one."
it("shelves the Threads someone else hosts under Shared, unless pinned, snoozed or settled", () => {
  expect(
    sectionsOf(
      [
        thread("mine"),
        thread("theirs", { host: "bo" }),
        thread("theirs-working", { host: "bo", projection: { revision: 2, through_entry: 1, display_status: "working" } }),
        thread("theirs-pinned", { host: "bo" }),
        thread("theirs-settled", { host: "bo" }),
      ],
      [placement("theirs-pinned", { pinnedAt: "2026-10-26T09:00:00Z" }), placement("theirs-settled", { state: "settled", settledAt: "2026-10-27T10:00:00Z" })],
    ),
  ).toMatchObject({ pinned: ["theirs-pinned"], active: ["mine"], shared: ["theirs", "theirs-working"], settled: ["theirs-settled"] });
});

// Spec: P3 of the F143 lead's run-frame proposal, for Johannes's "my focus is scattered" (F143; IM-THREADS, F108 "The
// sidebar IS the Inbox"): one entrance per task. A Run whose open step decides a change set the inbox lists under
// Waiting for you is reached through that inbox row, not a second row in Active or Shared; a pin, a snooze or a settle
// keeps its own place.
it("leaves a Run out of Active and Shared while the inbox leads into its open review", () => {
  expect(
    sectionsOf(
      [waitingAt("review", "cs-1"), waitingAt("their-review", "cs-2", { host: "bo" }), waitingAt("pinned-review", "cs-3"), thread("other")],
      [placement("pinned-review", { pinnedAt: "2026-10-26T09:00:00Z" })],
      reviewsOf(["review", "cs-1"], ["their-review", "cs-2"], ["pinned-review", "cs-3"]),
    ),
  ).toMatchObject({ pinned: ["pinned-review"], active: ["other"], shared: [] });
});

// Spec: Sol r1 R1, r2 and r3 on P3: the inbox's row is the Run's one entrance only while that Run waits to decide that
// change set. A Run that left the review (a Workflow switch withdraws its request but the change set stays open), even
// for another Workflow's step under the same key, one at another review, an inbox read before the step was decided, or a
// fork made at the open review (the inbox leads into the Run it forked from) keeps its row, so other work never vanishes
// from Active.
it("keeps a Run in Active when it isn't the Run the inbox leads into for that change set", () => {
  const { active } = sectionsOf(
    [waitingAt("switched", null), waitingAt("same-key", null), waitingAt("other-review", "cs-new"), thread("decided"), waitingAt("reviewing", "cs-4"), waitingAt("fork", "cs-4")],
    [],
    reviewsOf(["switched", "cs-left"], ["same-key", "cs-left"], ["other-review", "cs-old"], ["decided", "cs-done"], ["reviewing", "cs-4"]),
  );
  expect([...(active ?? [])].sort()).toEqual(["decided", "fork", "other-review", "same-key", "switched"]);
});

/** The change sets the inbox leads into, as [Run, change set] pairs. */
function reviewsOf(...pairs: readonly (readonly [string, string])[]): InboxSubjects {
  const byRun = new Map<string, Set<string>>();
  for (const [threadId, changeSetId] of pairs) byRun.set(threadId, (byRun.get(threadId) ?? new Set<string>()).add(changeSetId));
  return byRun;
}

/** A Run whose open person step, keyed `review` in every Workflow here, decides `changeSetId` (`null`: a text step). */
function waitingAt(threadId: string, changeSetId: string | null, facts: Partial<ThreadSummary> = {}): ThreadSummary {
  const step = { request_entry: 7, step_key: "review", response_kind: changeSetId === null ? "text" : "review_change_set", audience: "change_set_curators" as const, change_set_id: changeSetId };
  return thread(threadId, { projection: { revision: 1, through_entry: 7, display_status: "saved", open_human_step: step }, ...facts });
}
