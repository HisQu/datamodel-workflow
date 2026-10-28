import { describe, expect, it } from "vitest";
import { threadActionLayout, type ThreadActionFacts } from "./threadActionLayout";

const HOST_SAVED: ThreadActionFacts = {
  state: "saved",
  viewerIsHost: true,
  mayWrite: true,
  mayFork: true,
  maySaveAsWorkflow: true,
  mayRunOnManyDocuments: false,
  workflow: "none",
};
const HOST_LIVE: ThreadActionFacts = { ...HOST_SAVED, state: "live" };
const READER_SAVED: ThreadActionFacts = { ...HOST_SAVED, viewerIsHost: false, mayWrite: false, maySaveAsWorkflow: false };

describe("the header's actions", () => {
  it("shows every action the host has on one row, none hidden (F67)", () => {
    expect(threadActionLayout({ ...HOST_LIVE, mayRunOnManyDocuments: true, workflow: "active" }).actions).toEqual([
      "fork",
      "saveAsWorkflow",
      "runOnManyDocuments",
      "handOff",
      "leaveWorkflow",
    ]);
    expect(threadActionLayout({ ...HOST_SAVED, workflow: "left" }).actions).toContain("resumeWorkflow");
    expect(threadActionLayout({ ...HOST_SAVED, workflow: "completed" }).actions).not.toContain("leaveWorkflow");
  });

  it("has no Go offline, answering switch or Close: the PC, the agent and settling own them (F69)", () => {
    const actions: readonly string[] = threadActionLayout({ ...HOST_LIVE, mayRunOnManyDocuments: true, workflow: "active" }).actions;
    for (const removed of ["goOffline", "answerEveryMessage", "answerWhenAddressed", "close"]) {
      expect(actions).not.toContain(removed);
    }
  });

  it("offers a reader only what members may do, Fork leading", () => {
    expect(threadActionLayout(READER_SAVED)).toEqual({ actions: ["fork"], leading: "fork" });
    expect(threadActionLayout({ ...READER_SAVED, mayFork: false })).toEqual({ actions: [], leading: null });
    expect(threadActionLayout(HOST_LIVE).leading).toBeNull();
  });

  it("lets the host reopen a Thread closed before F69, and nothing else that writes", () => {
    expect(threadActionLayout({ ...HOST_SAVED, state: "closed", mayWrite: false })).toEqual({ actions: ["reopen", "fork", "saveAsWorkflow"], leading: "reopen" });
    expect(threadActionLayout({ ...READER_SAVED, state: "closed" }).actions).toEqual(["fork"]);
  });
});
