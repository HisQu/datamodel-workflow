import { expect, it } from "vitest";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { isOrderKey, keyBetween, orderKeyAssignments } from "./orderKeys";
import { planPinMove, planThreadDrop } from "./threadDrops";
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
  openTurn: null,
  openHumanStepEntry: null,
  lastTurnFailed: false,
  workflowStepFailed: false,
  canSettleOrSnooze: true,
  subject: null,
  ...facts,
});
const placement = (threadId: string, facts: Partial<ThreadPlacement>): ThreadPlacement => ({
  threadId, state: "active", pinnedAt: null, pinOrderKey: null, settledAt: null, snoozedAt: null, snoozedUntil: null, wokeAt: null, returnedAt: null, ...facts,
});
const sectionsOf = (threads: readonly ThreadSummary[], placements: readonly ThreadPlacement[]) =>
  threadSections(threads, new Map(placements.map((one) => [one.threadId, one])), NOW);

// Spec: F44, T3 Code's threadSort keys: lowercase, never ending in "a", always one between two neighbours.
it("makes T3 Code's order keys: one between neighbours, or fresh ones when none fits", () => {
  expect(keyBetween(null, null)).toBe("n");
  const between = keyBetween("b", "c");
  expect(between !== null && "b" < between && between < "c" && isOrderKey(between)).toBe(true);
  expect(keyBetween("c", "b")).toBeNull();
  expect(isOrderKey("ma")).toBe(false);
  // Unkeyed neighbours: the whole list gets fresh, evenly spread keys, in order.
  const fresh = orderKeyAssignments(["x", "y", "z"], new Map([["x", null], ["y", null], ["z", null]]), "y");
  expect(fresh.map((assignment) => assignment.id)).toEqual(["x", "y", "z"]);
  const keys = fresh.map((assignment) => assignment.orderKey);
  expect([...keys].sort()).toEqual(keys);
  expect(keys.every(isOrderKey)).toBe(true);
});

// Spec: F44, T3 Code's drop planner: onto Pinned pin it at that place, onto Settled settle it, onto Active bring it back; Working stays put.
it("plans a drop as T3 Code does", () => {
  const sections = sectionsOf(
    [
      thread("pin-1"),
      thread("pin-2"),
      thread("idle"),
      thread("busy", { openTurn: { turnId: "t", state: "running" }, canSettleOrSnooze: false }),
      thread("settled"),
      thread("snoozed-pin"),
    ],
    [
      placement("pin-1", { pinnedAt: "2026-10-26T09:00:00Z", pinOrderKey: "f" }),
      placement("pin-2", { pinnedAt: "2026-10-26T09:00:00Z", pinOrderKey: "s" }),
      placement("settled", { state: "settled", settledAt: "2026-10-27T10:00:00Z" }),
      placement("snoozed-pin", { state: "snoozed", pinnedAt: "2026-10-26T09:00:00Z", snoozedAt: "2026-10-27T10:00:00Z", snoozedUntil: "2026-10-28T09:00:00Z" }),
    ],
  );
  const between = planThreadDrop(sections, "idle", { section: "pinned", beforeThreadId: "pin-2" });
  expect(between).toHaveLength(1);
  const key = between[0]?.pinOrderKey ?? "";
  expect(between[0]).toMatchObject({ threadId: "idle", event: "pin" });
  expect("f" < key && key < "s").toBe(true);
  expect(planThreadDrop(sections, "pin-1", { section: "active", beforeThreadId: null })).toEqual([{ threadId: "pin-1", event: "unpin" }]);
  expect(planThreadDrop(sections, "settled", { section: "active", beforeThreadId: null })).toEqual([{ threadId: "settled", event: "unsettle" }]);
  expect(planThreadDrop(sections, "snoozed-pin", { section: "active", beforeThreadId: null })).toEqual([
    { threadId: "snoozed-pin", event: "wake" },
    { threadId: "snoozed-pin", event: "unpin" },
  ]);
  expect(planThreadDrop(sections, "idle", { section: "settled", beforeThreadId: null })).toEqual([{ threadId: "idle", event: "settle" }]);
  // Active keeps its own order; a working Thread doesn't move, nor settles while busy.
  expect(planThreadDrop(sections, "idle", { section: "active", beforeThreadId: null })).toEqual([]);
  expect(planThreadDrop(sections, "busy", { section: "pinned", beforeThreadId: null })).toEqual([]);
  // Alt+Up on the second pin puts it first: a key before "f".
  const up = planPinMove(sections, "pin-2", "up");
  expect(up).toHaveLength(1);
  expect((up[0]?.pinOrderKey ?? "z") < "f").toBe(true);
  expect(planPinMove(sections, "pin-1", "up")).toEqual([]);
});
