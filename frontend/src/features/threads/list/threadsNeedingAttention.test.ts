import { expect, it } from "vitest";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { threadsNeedingAttention } from "./threadsNeedingAttention";

const thread = (threadId: string, facts: Partial<ThreadSummary> = {}): ThreadSummary => ({
  threadId,
  projectId: "project",
  title: `Fictional ${threadId}`,
  parent: null,
  state: "live",
  host: "ada",
  lastEntryNumber: 3,
  lastEntryAt: "2026-10-20T12:00:00Z",
  openTurn: null,
  openHumanStepEntry: null,
  lastTurnFailed: false,
  workflowStepFailed: false, canSettleOrSnooze: true,
  subject: null,
  ...facts,
});

it("groups what needs someone: waiting for a person, failed, at work; in list order", () => {
  const groups = threadsNeedingAttention([
    thread("working", { openTurn: { turnId: "t", state: "running" } }),
    thread("idle"),
    thread("failed", { lastTurnFailed: true }),
    thread("waiting", { openHumanStepEntry: 4 }),
    thread("saved", { state: "saved" }),
    thread("waiting-too", { state: "saved", openHumanStepEntry: 7 }),
  ]);
  expect(groups.map((group) => [group.status, group.threads.map((summary) => summary.threadId)])).toEqual([
    ["input", ["waiting", "waiting-too"]],
    ["failed", ["failed"]],
    ["working", ["working"]],
  ]);
});

it("is empty when nothing needs anyone", () => {
  expect(threadsNeedingAttention([thread("idle"), thread("saved", { state: "saved" }), thread("closed", { state: "closed", lastTurnFailed: true })])).toEqual([]);
});
