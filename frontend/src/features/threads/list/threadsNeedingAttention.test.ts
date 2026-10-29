import { expect, it } from "vitest";
import type { ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { threadSections } from "./threadSections";
import { threadsNeedingAttention } from "./threadsNeedingAttention";

const NOW = Date.parse("2026-10-27T12:00:00Z");

const thread = (threadId: string, facts: Partial<ThreadSummary> = {}): ThreadSummary => ({
  threadId,
  projectId: "project",
  title: `Fictional ${threadId}`,
  parent: null,
  state: "live",
  host: "ada",
  createdAt: "2026-10-20T09:00:00Z",
  latestTurnRequestedAt: null,
  latestTurnFinishedAt: null,
  latestPersonWrittenAt: null,
  lastEntryNumber: 3,
  lastEntryAt: "2026-10-20T12:00:00Z",
  openTurn: null,
  openHumanStepEntry: null,
  lastTurnFailed: false,
  workflowStepFailed: false,
  canSettleOrSnooze: true,
  subject: null,
  ...facts,
});
const placement = (threadId: string, facts: Partial<ThreadPlacement>): ThreadPlacement => ({
  threadId, state: "active", pinnedAt: null, pinRank: null, settledAt: null, snoozedAt: null, snoozedUntil: null, wokeAt: null, returnedAt: null, ...facts,
});
const groupsOf = (threads: readonly ThreadSummary[], placements: readonly ThreadPlacement[] = []) =>
  threadsNeedingAttention(threadSections(threads, new Map(placements.map((one) => [one.threadId, one])), NOW)).map((group) => [
    group.status,
    group.threads.map((summary) => summary.threadId),
  ]);

// Spec: design review item 6 with F44: Input first, then failed, then at work; each in the sidebar's order (T3 Code's).
it("groups what needs someone, Input first, in the sidebar's order", () => {
  expect(
    groupsOf([
      thread("working", { openTurn: { turnId: "t", state: "running", awaitingApproval: false } }),
      thread("idle"),
      thread("failed", { lastTurnFailed: true }),
      thread("waiting", { openHumanStepEntry: 4, latestTurnFinishedAt: "2026-10-21T12:00:00Z" }),
      thread("saved", { state: "saved" }),
      thread("waiting-too", { state: "saved", openHumanStepEntry: 7, latestTurnFinishedAt: "2026-10-22T12:00:00Z" }),
    ]),
  ).toEqual([
    ["input", ["waiting-too", "waiting"]],
    ["failed", ["failed"]],
    ["working", ["working"]],
  ]);
});

// Spec: F44: a pinned Thread leads its group, and what the person snoozed or settled stays out, as in the sidebar.
it("puts pinned Threads first and leaves snoozed and settled ones out", () => {
  expect(
    groupsOf(
      [
        thread("recent", { openHumanStepEntry: 4, latestTurnFinishedAt: "2026-10-26T12:00:00Z" }),
        thread("pinned", { openHumanStepEntry: 5 }),
        thread("snoozed", { lastTurnFailed: true }),
        thread("settled", { lastTurnFailed: true }),
      ],
      [
        placement("pinned", { pinnedAt: "2026-10-25T09:00:00Z" }),
        placement("snoozed", { state: "snoozed", snoozedAt: "2026-10-27T10:00:00Z", snoozedUntil: "2026-10-28T09:00:00Z" }),
        placement("settled", { state: "settled", settledAt: "2026-10-27T10:00:00Z" }),
      ],
    ),
  ).toEqual([["input", ["pinned", "recent"]]]);
});

it("is empty when nothing needs anyone", () => {
  expect(groupsOf([thread("idle"), thread("saved", { state: "saved" }), thread("closed", { state: "closed", lastTurnFailed: true })])).toEqual([]);
});
