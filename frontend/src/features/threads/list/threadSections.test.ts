import { expect, it } from "vitest";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { THREAD_SECTIONS, confirmedNow, threadSections, waitingForInput } from "./threadSections";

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
  projection: { revision: 1, through_entry: 1, display_status: "done" },
  canSettle: true, canSnooze: true,
  subject: null,
  ...facts,
});
const placement = (threadId: string, facts: Partial<ThreadPlacement>): ThreadPlacement => ({
  threadId, state: "active", pinnedAt: null, pinRank: null, settledAt: null, snoozedAt: null, snoozedUntil: null, wokeAt: null, returnedAt: null, ...facts,
});
const sectionsOf = (threads: readonly ThreadSummary[], placements: readonly ThreadPlacement[]) => {
  const sections = threadSections(threads, new Map(placements.map((one) => [one.threadId, one])), NOW, "ada");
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

// Spec: Johannes, 30 Nov 13:40: "we don'T want to settle them we can hide them and unhide them sure". Only the person's
// own Runs may be settled, waiting or not, wherever they sit; module C refuses the rest.
it("lets the person settle only their own Runs", () => {
  const sections = threadSections(
    [waitingAt("mine", null), waitingAt("theirs", null, { host: "bo" }), waitingAt("theirs-pinned", null, { host: "bo" })],
    new Map([["theirs-pinned", placement("theirs-pinned", { pinnedAt: "2026-10-26T09:00:00Z" })]]),
    NOW,
    "ada",
  );
  const settleable = [...sections.pinned, ...sections.active, ...sections.shared].filter(({ canSettle }) => canSettle);
  expect(settleable.map(({ summary }) => summary.threadId)).toEqual(["mine"]);
  expect(threadSections([waitingAt("mine", null)], new Map(), NOW, null).active[0]?.canSettle).toBe(false);
});

// Spec: Johannes, 4 Nov 23:04, replacing run-frame P3's one inbox entrance: "one run is one thread like in t3 code, we
// don't dublicate jobs". A Run waiting at its review is its own row in its own section, once; a pin keeps its place.
it("lists a Run waiting at its review in its own section, once", () => {
  const sections = sectionsOf(
    [waitingAt("review", "cs-1"), waitingAt("their-review", "cs-2", { host: "bo" }), waitingAt("pinned-review", "cs-3"), thread("other")],
    [placement("pinned-review", { pinnedAt: "2026-10-26T09:00:00Z" })],
  );
  expect(sections["pinned"]).toEqual(["pinned-review"]);
  expect([...(sections["active"] ?? [])].sort()).toEqual(["other", "review"]);
  expect(sections["shared"]).toEqual(["their-review"]);
});

// Spec: Johannes, 5 Nov 15:35 (P4): other people's waiting Runs stay under Shared, grouped by host.
it("keeps a shared Run waiting for this person's input under Shared", () => {
  const sections = threadSections([waitingAt("their-review", "cs-2", { host: "bo" }), thread("their-other", { host: "bo" })], new Map(), NOW, "ada", new Set(["their-review"]));
  expect(sections.active.map((placed) => placed.summary.threadId)).toEqual([]);
  expect(sections.shared.map((placed) => placed.summary.threadId)).toEqual(["their-other", "their-review"]);
});

// Spec: Johannes, 5 Nov 08:45: "i don'T see why it shoudn'T jsut be in a run, as when there is action to do, it halts the
// run anyways". A Run that waits work for the person is in Active when snoozed, so its row is the one entrance; a pin keeps
// its place, which is in view. Johannes, 1 Dec 13:15: "I at least want to be able to settle them, not being able to settle
// them clutters the left sidebar": a Run the person settled stays settled while it waits.
it("puts a snoozed Run waiting for this person in Active; a pinned one stays pinned, a settled one settled", () => {
  const sections = threadSections(
    [waitingAt("snoozed", "cs-1"), waitingAt("settled", "cs-2"), waitingAt("pinned", "cs-3"), thread("quiet-settled")],
    new Map([
      ["snoozed", placement("snoozed", { state: "snoozed", snoozedAt: "2026-10-26T09:00:00Z", snoozedUntil: "2026-11-30T09:00:00Z" })],
      ["settled", placement("settled", { state: "settled", settledAt: "2026-10-26T09:00:00Z" })],
      ["pinned", placement("pinned", { pinnedAt: "2026-10-26T09:00:00Z" })],
      ["quiet-settled", placement("quiet-settled", { state: "settled", settledAt: "2026-10-26T09:00:00Z" })],
    ]),
    NOW,
    "ada",
    new Set(["snoozed", "settled", "pinned"]),
  );
  expect(sections.active.map((placed) => placed.summary.threadId)).toEqual(["snoozed"]);
  expect(sections.pinned.map((placed) => placed.summary.threadId)).toEqual(["pinned"]);
  expect(sections.settled.map((placed) => placed.summary.threadId).sort()).toEqual(["quiet-settled", "settled"]);
});

/** A Run whose open person step, keyed `review` in every Workflow here, decides `changeSetId` (`null`: a text step). */
function waitingAt(threadId: string, changeSetId: string | null, facts: Partial<ThreadSummary> = {}): ThreadSummary {
  const step = { request_entry: 7, step_key: "review", response_kind: changeSetId === null ? "text" : "review_change_set", audience: "change_set_curators" as const, change_set_id: changeSetId };
  return thread(threadId, { projection: { revision: 1, through_entry: 7, display_status: "input", open_human_step: step }, ...facts });
}

// Spec: Johannes, 1 Dec 13:07 (seven waiting Runs) and 13:15: Settle all takes the Active Runs whose row says Input, by
// module C's status or a review waiting for this person, that may be settled; not a working one, nor one with no input.
it("offers Settle all for the Active Runs waiting for input that may be settled", () => {
  const sections = threadSections(
    [waitingAt("step-waits", null), thread("review-waits", { projection: { revision: 1, through_entry: 1, display_status: "ready" } }), waitingAt("busy", null, { canSettle: false }), thread("quiet")],
    new Map(),
    NOW,
    "ada",
    new Set(["review-waits"]),
  );
  expect(waitingForInput(sections.active, new Set(["review-waits"])).map((placed) => placed.summary.threadId).sort()).toEqual(["review-waits", "step-waits"]);
});

// Spec: Sol, 1 Dec, on Johannes's 13:15 Settle all: a Run answered while the confirmation was open no longer waits for
// input, so it isn't settled with the others; it is named apart.
it("settles only the confirmed Runs that still wait for input", () => {
  const placedRun = (threadId: string) => ({ summary: thread(threadId), placement: undefined, place: "active" as const, canSettle: true });
  const split = confirmedNow([placedRun("a"), placedRun("b"), placedRun("c")], [placedRun("a"), placedRun("c"), placedRun("d")]);
  expect(split.stillWaiting.map(({ summary }) => summary.threadId)).toEqual(["a", "c"]);
  expect(split.noLongerWaiting.map(({ summary }) => summary.threadId)).toEqual(["b"]);
});
