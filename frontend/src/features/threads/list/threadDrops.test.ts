import { expect, it } from "vitest";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { NO_DROP, pinRowTarget, planPinMove, planThreadDrop } from "./threadDrops";
import { threadSections } from "./threadSections";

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
const PINNED_AT = "2026-10-26T09:00:00Z";
const sections = threadSections(
  [
    thread("pin-1"),
    thread("pin-2"),
    thread("pin-3"),
    thread("idle"),
    thread("busy", {
      projection: { revision: 2, through_entry: 1, display_status: "working", waited_on_status: "working" },
      canSettle: false,
      canSnooze: false,
    }),
    thread("settled"),
    thread("snoozed-pin"),
  ],
  new Map(
    [
      placement("pin-1", { pinnedAt: PINNED_AT, pinRank: 0 }),
      placement("pin-2", { pinnedAt: PINNED_AT, pinRank: 1 }),
      placement("pin-3", { pinnedAt: PINNED_AT }),
      placement("settled", { state: "settled", settledAt: "2026-10-27T10:00:00Z" }),
      placement("snoozed-pin", {
        state: "snoozed",
        pinnedAt: PINNED_AT,
        snoozedAt: "2026-10-27T10:00:00Z",
        snoozedUntil: "2026-10-28T09:00:00Z",
      }),
    ].map((one) => [one.threadId, one]),
  ),
  NOW,
  "ada",
  "started",
);

// Spec: Johannes, 30 Nov 13:40: other people's Runs are hidden, not settled; dropping one on Settled does nothing.
it("doesn't settle someone else's Run by a drop", () => {
  const theirs = threadSections(
    [thread("theirs-pinned", { host: "bo" })],
    new Map([["theirs-pinned", placement("theirs-pinned", { pinnedAt: PINNED_AT })]]),
    NOW,
    "ada",
    "started",
  );
  expect(planThreadDrop(theirs, "theirs-pinned", { section: "settled", beforeThreadId: null })).toEqual(NO_DROP);
});

// Spec: R-9 (30 Nov 13:40): a hidden Run comes back to the list by a drop on Active, as a settled one does.
it("unhides someone else's Run dropped on Active", () => {
  const hidden = threadSections(
    [thread("theirs", { host: "bo" })],
    new Map([["theirs", placement("theirs", { state: "settled", settledAt: PINNED_AT })]]),
    NOW,
    "ada",
    "started",
  );
  expect(planThreadDrop(hidden, "theirs", { section: "active", beforeThreadId: null }).changes).toEqual([
    { threadId: "theirs", event: "unsettle" },
  ]);
});

// Spec: F44, T3 Code's drop planner: onto Pinned pin it at that place, onto Settled settle it, onto Active bring it back; Working stays put.
it("plans a drop as T3 Code does", () => {
  expect(planThreadDrop(sections, "idle", { section: "pinned", beforeThreadId: "pin-2" })).toEqual({
    changes: [{ threadId: "idle", event: "pin" }],
    pinOrder: ["pin-1", "idle", "pin-2", "pin-3"],
  });
  expect(planThreadDrop(sections, "pin-1", { section: "active", beforeThreadId: null }).changes).toEqual([
    { threadId: "pin-1", event: "unpin" },
  ]);
  expect(planThreadDrop(sections, "settled", { section: "active", beforeThreadId: null }).changes).toEqual([
    { threadId: "settled", event: "unsettle" },
  ]);
  expect(planThreadDrop(sections, "snoozed-pin", { section: "active", beforeThreadId: null }).changes).toEqual([
    { threadId: "snoozed-pin", event: "wake" },
    { threadId: "snoozed-pin", event: "unpin" },
  ]);
  expect(planThreadDrop(sections, "idle", { section: "settled", beforeThreadId: null })).toEqual({
    changes: [{ threadId: "idle", event: "settle" }],
    pinOrder: null,
  });
  // Active keeps its own order; a working Thread doesn't move, nor settles while busy.
  expect(planThreadDrop(sections, "idle", { section: "active", beforeThreadId: null })).toEqual(NO_DROP);
  expect(planThreadDrop(sections, "busy", { section: "pinned", beforeThreadId: null })).toEqual(NO_DROP);
  // Spec: F44 with Sol (27 Oct): a reorder is the person's new pin order in one request; it touches no neighbour's placement.
  // reorders pins by one new order, with no pin sent for the neighbours.
  expect(planThreadDrop(sections, "pin-3", { section: "pinned", beforeThreadId: "pin-1" })).toEqual({
    changes: [],
    pinOrder: ["pin-3", "pin-1", "pin-2"],
  });
});

// Spec: F44 with Sol (27 Oct): dropping a pin on itself changes nothing, on either half of its row, also while the filter hides the pin below it.
it("leaves a pin dropped on itself where it is", () => {
  for (const upperHalf of [true, false]) {
    expect(planThreadDrop(sections, "pin-1", pinRowTarget(sections, "pin-1", upperHalf))).toEqual(NO_DROP);
  }
  // Shown: pin-1 and pin-3; pin-2 hidden between them. Dropping pin-3 below pin-1 moves it there, past the hidden pin-2.
  expect(planThreadDrop(sections, "pin-3", pinRowTarget(sections, "pin-1", false)).pinOrder).toEqual([
    "pin-1",
    "pin-3",
    "pin-2",
  ]);
});

// Spec: F44, keyboard reordering: Alt+Up and Alt+Down move a pin past the one shown above or below; pins the filter hides keep their places.
it("moves a pin one shown place with the keyboard", () => {
  expect(planPinMove(sections, ["pin-1", "pin-2", "pin-3"], "pin-2", "up").pinOrder).toEqual([
    "pin-2",
    "pin-1",
    "pin-3",
  ]);
  expect(planPinMove(sections, ["pin-1", "pin-2", "pin-3"], "pin-1", "up")).toEqual(NO_DROP);
  // The filter hides pin-2: moving pin-1 down puts it after pin-3, the next pin shown; pin-2 stays in the order.
  expect(planPinMove(sections, ["pin-1", "pin-3"], "pin-1", "down").pinOrder).toEqual(["pin-2", "pin-3", "pin-1"]);
  expect(planPinMove(sections, ["pin-1", "pin-3"], "pin-3", "down")).toEqual(NO_DROP);
});
