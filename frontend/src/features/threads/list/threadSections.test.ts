import { expect, it } from "vitest";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import type { RunsOrder } from "../../../api/userPreferencesApi";
import { THREAD_SECTIONS, confirmedNow, threadSections, waitingForInput } from "./threadSections";

const NOW = Date.parse("2026-10-27T12:00:00Z");

const thread = (threadId: string, facts: Partial<ThreadSummary> = {}): ThreadSummary => ({
  threadId,
  projectId: "project",
  title: `Fictional ${threadId}`,
  parent: null,
  state: "live",
  host: "ada",
  createdAt: "2026-10-01T09:00:00Z",
  latestTurnRequestedAt: null,
  latestTurnFinishedAt: null,
  latestPersonWrittenAt: null,
  lastEntryNumber: 3,
  lastEntryAt: "2026-10-01T09:00:00Z",
  attachedConnector: null,
  projection: { revision: 1, through_entry: 1, display_status: "done", waited_on_status: "done" },
  canSettle: true,
  canSnooze: true,
  subject: null,
  ...facts,
});
const placement = (threadId: string, facts: Partial<ThreadPlacement>): ThreadPlacement => ({
  threadId,
  state: "active",
  pinnedAt: null,
  pinRank: null,
  settledAt: null,
  snoozedAt: null,
  snoozedUntil: null,
  wokeAt: null,
  returnedAt: null,
  ...facts,
});
/** The sections' Runs by ID; by last activity unless `order` says otherwise, the orders the specs below were written for. */
const sectionsOf = (
  threads: readonly ThreadSummary[],
  placements: readonly ThreadPlacement[],
  order: RunsOrder = "last_activity",
) => {
  const sections = threadSections(threads, new Map(placements.map((one) => [one.threadId, one])), NOW, "ada", order);
  return Object.fromEntries(
    THREAD_SECTIONS.map((section) => [section, sections[section].map((placed) => placed.summary.threadId)]),
  );
};

// Spec: F44 with Johannes (27 Oct): T3 Code's sidebar — Pinned, Active, Working, Snoozed, Settled; snoozed and settled outrank a pin.
it("puts each Thread in the first section that fits, as T3 Code does", () => {
  expect(
    sectionsOf(
      [
        thread("pinned"),
        thread("pinned-snoozed"),
        thread("idle"),
        thread("working", {
          projection: { revision: 2, through_entry: 1, display_status: "working", waited_on_status: "working" },
        }),
        thread("pinned-working", {
          projection: { revision: 2, through_entry: 1, display_status: "working", waited_on_status: "working" },
        }),
        thread("snoozed"),
        thread("settled"),
        thread("woke"),
      ],
      [
        placement("pinned", { pinnedAt: "2026-10-26T09:00:00Z" }),
        placement("pinned-snoozed", {
          state: "snoozed",
          pinnedAt: "2026-10-26T09:00:00Z",
          snoozedAt: "2026-10-27T10:00:00Z",
          snoozedUntil: "2026-10-28T09:00:00Z",
        }),
        placement("pinned-working", { pinnedAt: "2026-10-26T09:00:00Z" }),
        placement("snoozed", {
          state: "snoozed",
          snoozedAt: "2026-10-27T10:00:00Z",
          snoozedUntil: "2026-10-27T18:00:00Z",
        }),
        placement("settled", { state: "settled", settledAt: "2026-10-27T10:00:00Z" }),
        placement("woke", {
          state: "woke",
          snoozedAt: "2026-10-27T10:00:00Z",
          snoozedUntil: "2026-10-28T09:00:00Z",
          wokeAt: "2026-10-27T11:00:00Z",
        }),
      ],
    ),
  ).toEqual({
    pinned: ["pinned", "pinned-working"],
    active: ["woke", "idle"],
    working: ["working"],
    shared: [],
    snoozed: ["snoozed", "pinned-snoozed"],
    settled: ["settled"],
    hidden: [],
  });
});

// Spec: R-9 (30 Nov 13:40): others' Runs are hidden, not settled: a hidden one leaves Shared for a shelf of its own,
// also while it works or waits for the person, and Settled keeps the person's own.
it("lists someone else's Run under Hidden once hidden, and offers Hide on others' Runs only", () => {
  const aside = { state: "settled", settledAt: "2026-10-27T10:00:00Z" } as const;
  const working = { revision: 2, through_entry: 1, display_status: "working", waited_on_status: "working" } as const;
  const sections = threadSections(
    [
      thread("mine-settled"),
      thread("theirs", { host: "bo", canSettle: false, projection: working }),
      thread("theirs-hidden", { host: "bo", canSettle: false, projection: working }),
    ],
    new Map(
      [placement("mine-settled", aside), placement("theirs-hidden", aside)].map((one) => [one.threadId, one] as const),
    ),
    NOW,
    "ada",
    "started",
    new Set(["theirs-hidden"]),
  );
  const listed = (section: "shared" | "settled" | "hidden") =>
    sections[section].map(({ summary, canSettle, canHide }) => ({ id: summary.threadId, canSettle, canHide }));
  expect(listed("shared")).toEqual([{ id: "theirs", canSettle: false, canHide: true }]);
  expect(listed("hidden")).toEqual([{ id: "theirs-hidden", canSettle: false, canHide: true }]);
  expect(listed("settled")).toEqual([{ id: "mine-settled", canSettle: true, canHide: false }]);
  expect(sections.hidden[0]?.shown).toEqual({ clock: "hidden", at: aside.settledAt });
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
        placement("wakes-late", {
          state: "snoozed",
          snoozedAt: "2026-10-27T10:00:00Z",
          snoozedUntil: "2026-10-29T09:00:00Z",
        }),
        placement("wakes-soon", {
          state: "snoozed",
          snoozedAt: "2026-10-27T10:00:00Z",
          snoozedUntil: "2026-10-27T18:00:00Z",
        }),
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
    hidden: [],
  });
});

// Spec: F44 with Sol S3: T3 Code counts runs and returns for Active, and what a person wrote for Working; any other entry moves nothing.
it("orders by turns and what people wrote, not by any newer entry", () => {
  expect(
    sectionsOf(
      [
        thread("a", { latestTurnRequestedAt: "2026-10-27T10:00:00Z", lastEntryAt: "2026-10-27T12:00:00Z" }),
        thread("b", { latestTurnRequestedAt: "2026-10-27T11:00:00Z", lastEntryAt: "2026-10-27T11:00:00Z" }),
        thread("w1", {
          projection: { revision: 2, through_entry: 1, display_status: "working", waited_on_status: "working" },
          latestPersonWrittenAt: "2026-10-27T09:00:00Z",
          latestTurnRequestedAt: "2026-10-27T11:30:00Z",
        }),
        thread("w2", {
          projection: { revision: 2, through_entry: 1, display_status: "working", waited_on_status: "working" },
          latestPersonWrittenAt: "2026-10-27T10:00:00Z",
        }),
      ],
      [],
    ),
  ).toMatchObject({ active: ["b", "a"], working: ["w2", "w1"] });
});

// Spec: Johannes, 30 Nov 13:33: "by default sorted by when a Run's first message was sent, not resorted by the last
// comment; last activity is a sorting option and a personal preference"; the orchestrator's brief of 15 Dec: the time a
// row shows is the time its section orders by, and a settled row shows when it was settled, as T3 Code's.
it("orders Active, Working and Shared by start, newest first, when the person sorts by start, and each row shows that time", () => {
  const sections = threadSections(
    [
      thread("old-but-busy", { latestTurnFinishedAt: "2026-10-27T11:00:00Z" }),
      thread("new-and-quiet", { createdAt: "2026-10-20T09:00:00Z" }),
      thread("working", {
        createdAt: "2026-10-10T09:00:00Z",
        projection: { revision: 2, through_entry: 1, display_status: "working", waited_on_status: "working" },
        latestPersonWrittenAt: "2026-10-27T11:30:00Z",
      }),
      thread("theirs", { host: "bo", createdAt: "2026-10-05T09:00:00Z" }),
      thread("settled"),
    ],
    new Map([["settled", placement("settled", { state: "settled", settledAt: "2026-10-26T10:00:00Z" })]]),
    NOW,
    "ada",
    "started",
  );
  expect(sections.active.map(({ summary, shown }) => [summary.threadId, shown])).toEqual([
    ["new-and-quiet", { clock: "started", at: "2026-10-20T09:00:00Z" }],
    ["old-but-busy", { clock: "started", at: "2026-10-01T09:00:00Z" }],
  ]);
  expect(sections.working[0]?.shown).toEqual({ clock: "started", at: "2026-10-10T09:00:00Z" });
  expect(sections.shared[0]?.shown).toEqual({ clock: "started", at: "2026-10-05T09:00:00Z" });
  expect(sections.settled[0]?.shown).toEqual({ clock: "settled", at: "2026-10-26T10:00:00Z" });
});

// Spec: the owner, 15 Dec 10:07 ("some 20 hours ago for which i am pretty sure not all of them are actually at that
// time"): an entry nobody made, such as the connector going offline, is the Run's newest entry but neither moves it nor
// gives its row a time, under either order.
it("neither moves nor re-dates a Run for a connector notice", () => {
  const runs = [
    thread("noticed", {
      createdAt: "2026-10-01T09:00:00Z",
      latestTurnFinishedAt: "2026-10-02T09:00:00Z",
      lastEntryAt: "2026-10-27T11:59:00Z",
    }),
    thread("worked", {
      createdAt: "2026-10-01T10:00:00Z",
      latestTurnFinishedAt: "2026-10-03T09:00:00Z",
      lastEntryAt: "2026-10-03T09:00:00Z",
    }),
  ];
  for (const order of ["started", "last_activity"] as const) {
    const active = threadSections(runs, new Map(), NOW, "ada", order).active;
    expect(active.map(({ summary }) => summary.threadId)).toEqual(["worked", "noticed"]);
    expect(active.map(({ shown }) => shown.at)).not.toContain("2026-10-27T11:59:00Z");
  }
  expect(threadSections(runs, new Map(), NOW, "ada", "last_activity").active[1]?.shown).toEqual({
    clock: "last_activity",
    at: "2026-10-02T09:00:00Z",
  });
});

// Spec: the orchestrator's brief of 15 Dec, point 4: Pinned keeps its drag order, Snoozed and Settled theirs, whatever
// the person's order.
it("keeps Pinned in drag order, Snoozed by wake time and Settled by settle time under either order", () => {
  const runs = [
    thread("pin-dragged-second", { createdAt: "2026-10-20T09:00:00Z" }),
    thread("pin-dragged-first"),
    thread("wakes-late", { createdAt: "2026-10-20T09:00:00Z" }),
    thread("wakes-soon"),
    thread("settled-late"),
    thread("settled-early", { createdAt: "2026-10-20T09:00:00Z" }),
  ];
  const placements = [
    placement("pin-dragged-second", { pinnedAt: "2026-10-26T09:00:00Z", pinRank: 2 }),
    placement("pin-dragged-first", { pinnedAt: "2026-10-26T09:00:00Z", pinRank: 1 }),
    placement("wakes-late", {
      state: "snoozed",
      snoozedAt: "2026-10-27T10:00:00Z",
      snoozedUntil: "2026-10-29T09:00:00Z",
    }),
    placement("wakes-soon", {
      state: "snoozed",
      snoozedAt: "2026-10-27T10:00:00Z",
      snoozedUntil: "2026-10-27T18:00:00Z",
    }),
    placement("settled-late", { state: "settled", settledAt: "2026-10-27T10:00:00Z" }),
    placement("settled-early", { state: "settled", settledAt: "2026-10-20T10:00:00Z" }),
  ];
  for (const order of ["started", "last_activity"] as const) {
    expect(sectionsOf(runs, placements, order)).toMatchObject({
      pinned: ["pin-dragged-first", "pin-dragged-second"],
      snoozed: ["wakes-soon", "wakes-late"],
      settled: ["settled-late", "settled-early"],
    });
  }
});

// Spec: F109, Johannes (29 Oct): "Just because a thread was shared to us does not mean we can't do that through showing it in a category on the left. Just like settled is one."
it("shelves the Threads someone else hosts under Shared, unless pinned, snoozed or hidden", () => {
  expect(
    sectionsOf(
      [
        thread("mine"),
        thread("theirs", { host: "bo" }),
        thread("theirs-working", {
          host: "bo",
          projection: { revision: 2, through_entry: 1, display_status: "working", waited_on_status: "working" },
        }),
        thread("theirs-pinned", { host: "bo" }),
        thread("theirs-hidden", { host: "bo" }),
      ],
      [
        placement("theirs-pinned", { pinnedAt: "2026-10-26T09:00:00Z" }),
        placement("theirs-hidden", { state: "settled", settledAt: "2026-10-27T10:00:00Z" }),
      ],
    ),
  ).toMatchObject({
    pinned: ["theirs-pinned"],
    active: ["mine"],
    shared: ["theirs", "theirs-working"],
    settled: [],
    hidden: ["theirs-hidden"],
  });
});

// Spec: Johannes, 30 Nov 13:40: "we don'T want to settle them we can hide them and unhide them sure". Only the person's
// own Runs may be settled, waiting or not, wherever they sit; module C refuses the rest.
it("lets the person settle only their own Runs", () => {
  const sections = threadSections(
    [
      waitingAt("mine", null),
      waitingAt("theirs", null, { host: "bo" }),
      waitingAt("theirs-pinned", null, { host: "bo" }),
    ],
    new Map([["theirs-pinned", placement("theirs-pinned", { pinnedAt: "2026-10-26T09:00:00Z" })]]),
    NOW,
    "ada",
    "started",
  );
  const settleable = [...sections.pinned, ...sections.active, ...sections.shared].filter(({ canSettle }) => canSettle);
  expect(settleable.map(({ summary }) => summary.threadId)).toEqual(["mine"]);
  expect(threadSections([waitingAt("mine", null)], new Map(), NOW, null, "started").active[0]?.canSettle).toBe(false);
});

// Spec: Johannes, 4 Nov 23:04, replacing run-frame P3's one inbox entrance: "one run is one thread like in t3 code, we
// don't dublicate jobs". A Run waiting at its review is its own row in its own section, once; a pin keeps its place.
it("lists a Run waiting at its review in its own section, once", () => {
  const sections = sectionsOf(
    [
      waitingAt("review", "cs-1"),
      waitingAt("their-review", "cs-2", { host: "bo" }),
      waitingAt("pinned-review", "cs-3"),
      thread("other"),
    ],
    [placement("pinned-review", { pinnedAt: "2026-10-26T09:00:00Z" })],
  );
  expect(sections["pinned"]).toEqual(["pinned-review"]);
  expect([...(sections["active"] ?? [])].sort()).toEqual(["other", "review"]);
  expect(sections["shared"]).toEqual(["their-review"]);
});

// Spec: Johannes, 5 Nov 15:35 (P4): other people's waiting Runs stay under Shared, grouped by host.
it("keeps a shared Run waiting for this person's input under Shared", () => {
  const sections = threadSections(
    [waitingAt("their-review", "cs-2", { host: "bo" }), thread("their-other", { host: "bo" })],
    new Map(),
    NOW,
    "ada",
    "last_activity",
    new Set(["their-review"]),
  );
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
      [
        "snoozed",
        placement("snoozed", {
          state: "snoozed",
          snoozedAt: "2026-10-26T09:00:00Z",
          snoozedUntil: "2026-11-30T09:00:00Z",
        }),
      ],
      ["settled", placement("settled", { state: "settled", settledAt: "2026-10-26T09:00:00Z" })],
      ["pinned", placement("pinned", { pinnedAt: "2026-10-26T09:00:00Z" })],
      ["quiet-settled", placement("quiet-settled", { state: "settled", settledAt: "2026-10-26T09:00:00Z" })],
    ]),
    NOW,
    "ada",
    "started",
    new Set(["snoozed", "settled", "pinned"]),
  );
  expect(sections.active.map((placed) => placed.summary.threadId)).toEqual(["snoozed"]);
  expect(sections.pinned.map((placed) => placed.summary.threadId)).toEqual(["pinned"]);
  expect(sections.settled.map((placed) => placed.summary.threadId).sort()).toEqual(["quiet-settled", "settled"]);
});

/** A Run whose open person step, keyed `review` in every Workflow here, decides `changeSetId` (`null`: a text step). */
function waitingAt(threadId: string, changeSetId: string | null, facts: Partial<ThreadSummary> = {}): ThreadSummary {
  const step = {
    request_entry: 7,
    step_key: "review",
    response_kind: changeSetId === null ? "text" : "review_change_set",
    audience: "change_set_curators" as const,
    change_set_id: changeSetId,
  };
  return thread(threadId, {
    projection: {
      revision: 1,
      through_entry: 7,
      display_status: "input",
      waited_on_status: "input",
      open_human_step: step,
    },
    ...facts,
  });
}

// Spec: Johannes, 1 Dec 13:07 (seven waiting Runs) and 13:15: Settle all takes the Active Runs whose row says Input,
// by the status module C serves this person (WEB-1: a ready Run it says waits for them), that may be settled; not a
// working one, nor one with no input, nor a ready Run module C doesn't say waits for them.
it("offers Settle all for the Active Runs waiting for input that may be settled", () => {
  const ready = { revision: 1, through_entry: 1, display_status: "ready", waited_on_status: "input" } as const;
  const sections = threadSections(
    [
      waitingAt("step-waits", null),
      thread("review-waits", { projection: ready }),
      thread("ready-for-no-one", { projection: ready }),
      waitingAt("busy", null, { canSettle: false }),
      thread("quiet"),
    ],
    new Map(),
    NOW,
    "ada",
    "started",
    new Set(["review-waits"]),
  );
  expect(
    waitingForInput(sections.active, new Set(["review-waits"]))
      .map((placed) => placed.summary.threadId)
      .sort(),
  ).toEqual(["review-waits", "step-waits"]);
});

// Spec: Sol, 1 Dec, on Johannes's 13:15 Settle all: a Run answered while the confirmation was open no longer waits for
// input, so it isn't settled with the others; it is named apart.
it("settles only the confirmed Runs that still wait for input", () => {
  const placedRun = (threadId: string) => ({
    summary: thread(threadId),
    placement: undefined,
    place: "active" as const,
    canSettle: true,
    canHide: false,
    shown: { clock: "started" as const, at: "2026-10-01T09:00:00Z" },
  });
  const split = confirmedNow(
    [placedRun("a"), placedRun("b"), placedRun("c")],
    [placedRun("a"), placedRun("c"), placedRun("d")],
  );
  expect(split.stillWaiting.map(({ summary }) => summary.threadId)).toEqual(["a", "c"]);
  expect(split.noLongerWaiting.map(({ summary }) => summary.threadId)).toEqual(["b"]);
});
