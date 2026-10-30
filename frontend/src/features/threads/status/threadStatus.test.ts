import { describe, expect, it } from "vitest";
import type { EntryPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { lastTurnFailed, listedStatusFacts, openHumanStepEntry, supersededRequests, threadDisplayStatus, type ThreadStatusFacts } from "./threadStatus";

const IDLE_LIVE: ThreadStatusFacts = {
  state: "live",
  openTurnState: undefined,
  openTurnAwaitsApproval: false,
  openTurnWaitsForSlot: false,
  openHumanStepEntry: null,
  lastTurnFailed: false,
  stepFailed: false,
};

function entry(number: number, payload: EntryPayload): ThreadEntry {
  return { thread_id: "0192f0c6-0000-7000-8000-00000000000a", number, at: "2026-10-19T12:00:00Z", author: { kind: "system" }, payload };
}

const humanStep = (number: number) =>
  entry(number, { kind: "human_step_requested", step_key: "review", step: "step-1@v1", instructions: "Check it.", inputs: [], response: { kind: "text" } });
const humanInput = (number: number, answers: number) =>
  entry(number, { kind: "human_input", answers_entry: answers, comment: "Fine.", choice: null, result: null });
const finished = (number: number, outcome: "completed" | "failed") =>
  entry(number, {
    kind: "turn_finished",
    turn_id: "turn-1",
    request_entry: number - 1,
    outcome,
    stop_reason: null,
    agent_messages: [],
    local_tool_calls: [],
    output_entry: null,
    usage: { records: [], total: { input_tokens: null, output_tokens: null, cached_input_tokens: null, reasoning_tokens: null, cost: null } },
    agent: null,
    session_use: null,
    agent_compacted_context: false,
    provider_contact: "none",
    problem: null,
    connector_id: null,
    permission_profile: "dmw_tools_only",
    started_at: null,
    finished_at: null,
    redacted_patterns: [],
    reported_by: "connector",
  });
const later = (number: number) => entry(number, { kind: "workflow_event", event: "resumed", step_key: null, workflow: null });

describe("thread display status", () => {
  it("shows closed above everything", () => {
    expect(threadDisplayStatus({ ...IDLE_LIVE, state: "closed", openTurnState: "running" })).toBe("closed");
  });

  it("shows working only while a live Thread has an open turn", () => {
    expect(threadDisplayStatus({ ...IDLE_LIVE, openTurnState: "queued" })).toBe("working");
    expect(threadDisplayStatus({ ...IDLE_LIVE, openTurnState: "completed" })).toBe("live");
    expect(threadDisplayStatus({ ...IDLE_LIVE, state: "saved", openTurnState: "queued" })).toBe("saved");
  });

  it("shows a turn waiting for a free slot on the host's PC as waiting, not working (X-2)", () => {
    expect(threadDisplayStatus({ ...IDLE_LIVE, openTurnState: "queued", openTurnWaitsForSlot: true })).toBe("waiting");
    expect(threadDisplayStatus({ ...IDLE_LIVE, openTurnState: "dispatched", openTurnWaitsForSlot: true })).toBe("waiting");
    expect(threadDisplayStatus({ ...IDLE_LIVE, openTurnState: "queued", openTurnWaitsForSlot: true, openTurnAwaitsApproval: true })).toBe("approval");
  });

  it("shows a waiting human step before a failure", () => {
    expect(threadDisplayStatus({ ...IDLE_LIVE, openHumanStepEntry: 7, lastTurnFailed: true })).toBe("input");
    expect(threadDisplayStatus({ ...IDLE_LIVE, lastTurnFailed: true })).toBe("failed");
    expect(threadDisplayStatus({ ...IDLE_LIVE, state: "saved", stepFailed: true })).toBe("failed");
  });

  it("folds human steps over entries in order", () => {
    expect(openHumanStepEntry(null, [humanStep(4)])).toBe(4);
    expect(openHumanStepEntry(null, [humanStep(4), humanInput(5, 4)])).toBeNull();
    expect(openHumanStepEntry(4, [humanInput(5, 4)])).toBeNull();
    expect(openHumanStepEntry(4, [entry(5, { kind: "workflow_event", event: "skipped", step_key: "other", workflow: null })])).toBe(4);
    expect(openHumanStepEntry(4, [entry(5, { kind: "workflow_event", event: "left", step_key: null, workflow: null })])).toBeNull();
  });

  it("keeps a review step waiting after one curator's approval, until a settling answer (ADR-0026 D2)", () => {
    const answer = (number: number, decision: "approve" | "merge") =>
      entry(number, { kind: "human_input", answers_entry: 4, comment: null, choice: null, result: null, review: { decision, acknowledgement: null, release: null, send_back_to: null } } as never);
    expect(openHumanStepEntry(null, [humanStep(4), answer(5, "approve")])).toBe(4);
    expect(openHumanStepEntry(null, [humanStep(4), answer(5, "approve"), answer(6, "merge")])).toBeNull();
  });

  it("counts the latest finished turn", () => {
    expect(lastTurnFailed([finished(3, "failed")])).toBe(true);
    expect(lastTurnFailed([finished(3, "failed"), later(4)])).toBe(true);
    expect(lastTurnFailed([finished(3, "failed"), finished(5, "completed")])).toBe(false);
    expect(lastTurnFailed([])).toBe(false);
  });

  it("reads the same status from a Thread list line as from the Thread (Q-61)", () => {
    const listed: ThreadSummary = {
      threadId: "0192f0c6-0000-7000-8000-00000000000a",
      projectId: "0192f0c6-0000-7000-8000-0000000000p1",
      title: "Fictional Thread", attachedConnector: null, awaitingApprovals: [],
      parent: null,
      state: "live",
      host: "0192f0c6-0000-7000-8000-0000000000a1",
      lastEntryNumber: 7,
      lastEntryAt: "2026-10-19T12:00:00Z",
      openTurn: { turnId: "turn-1", state: null, awaitingApproval: false, waitingForSlotSince: null },
      openHumanStepEntry: null,
      lastTurnFailed: false,
      workflowStepFailed: true,
    canSettleOrSnooze: false, createdAt: "2026-10-01T09:00:00Z", latestTurnRequestedAt: null, latestTurnFinishedAt: null, latestPersonWrittenAt: null,
    };
    expect(threadDisplayStatus(listedStatusFacts(listed))).toBe("working");
    // A tool waiting for its approval on the host's PC is not at work (TR-B1-01).
    expect(threadDisplayStatus(listedStatusFacts({ ...listed, openTurn: { turnId: "turn-1", state: "queued", awaitingApproval: true, waitingForSlotSince: null } }))).toBe("approval");
    // Still waiting once the connector stayed away and the Thread was saved (Sol r1 S3).
    expect(threadDisplayStatus(listedStatusFacts({ ...listed, state: "saved", openTurn: { turnId: "turn-1", state: "queued", awaitingApproval: true, waitingForSlotSince: null } }))).toBe("approval");
    expect(threadDisplayStatus(listedStatusFacts({ ...listed, openTurn: { turnId: "turn-1", state: "failed", awaitingApproval: false, waitingForSlotSince: null } }))).toBe("failed");
    expect(threadDisplayStatus(listedStatusFacts({ ...listed, openTurn: { turnId: "turn-1", state: "queued", awaitingApproval: false, waitingForSlotSince: "2026-10-19T12:00:01Z" } }))).toBe("waiting");
    expect(threadDisplayStatus(listedStatusFacts({ ...listed, openTurn: null, openHumanStepEntry: 6 }))).toBe("input");
  });
});

describe("a review superseded by a rerun's newer output (RF-03)", () => {
  // Only the fields the status reads; a real request entry holds the whole frozen turn.
  const superseded = (number: number, request: number) =>
    entry(number, { kind: "turn_requested", turn_id: "rerun-1", step_key: "annotate", step: null, supersedes: request } as unknown as EntryPayload);

  it("closes the waiting request, and a later request is open again", () => {
    expect(openHumanStepEntry(null, [humanStep(4), superseded(5, 4)])).toBeNull();
    expect(openHumanStepEntry(null, [humanStep(4), superseded(5, 4), humanStep(9)])).toBe(9);
  });

  it("names the requests it superseded", () => {
    expect([...supersededRequests([humanStep(4), superseded(5, 4), humanStep(9), humanInput(10, 4)])]).toEqual([4]);
  });
});
