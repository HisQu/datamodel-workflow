import { describe, expect, it } from "vitest";
import { threadActionLayout, type ThreadActionFacts } from "./threadActionLayout";

const NONE: ThreadActionFacts = {
  reopen: false,
  fork: false,
  saveAsWorkflow: false,
  runOnManyDocuments: false,
  handOff: false,
  leaveWorkflow: false,
  resumeWorkflow: false,
  remove: false,
  mayWrite: false,
  forkAtLatestLacking: false,
};
/** A live Run's host, with a Workflow followed and a batch possible. */
const HOST_LIVE: ThreadActionFacts = { ...NONE, fork: true, saveAsWorkflow: true, runOnManyDocuments: true, handOff: true, leaveWorkflow: true, mayWrite: true };
const READER: ThreadActionFacts = { ...NONE, fork: true };

describe("the header's actions", () => {
  // Who has which is module C's (W-22 slice 4, tests/threads/domain/test_viewer_actions.py); the header orders them.
  it("shows every action the host has on one row, none hidden (F67)", () => {
    expect(threadActionLayout(HOST_LIVE).actions).toEqual(["fork", "saveAsWorkflow", "runOnManyDocuments", "handOff", "leaveWorkflow"]);
  });

  it("has no Go offline, answering switch or Close: the PC, the agent and settling own them (F69)", () => {
    const actions: readonly string[] = threadActionLayout(HOST_LIVE).actions;
    for (const removed of ["goOffline", "answerEveryMessage", "answerWhenAddressed", "close"]) {
      expect(actions).not.toContain(removed);
    }
  });

  it("leads a viewer who can't write to Fork, and a closed Run's host to Reopen", () => {
    expect(threadActionLayout(READER)).toEqual({ actions: ["fork"], leading: "fork" });
    expect(threadActionLayout(NONE)).toEqual({ actions: [], leading: null });
    expect(threadActionLayout(HOST_LIVE).leading).toBeNull();
    expect(threadActionLayout({ ...READER, reopen: true, saveAsWorkflow: true })).toEqual({ actions: ["reopen", "fork", "saveAsWorkflow"], leading: "reopen" });
  });

  // Johannes, 3 Nov 23:45: he removes a broken Run himself in the app; the erasure is for who may delete the project.
  it("offers Remove last, to whoever may delete the project, and never leads with it", () => {
    expect(threadActionLayout({ ...HOST_LIVE, remove: true }).actions.at(-1)).toBe("remove");
    expect(threadActionLayout({ ...READER, remove: true })).toEqual({ actions: ["fork", "remove"], leading: "fork" });
    expect(threadActionLayout(HOST_LIVE).actions).not.toContain("remove");
  });
});

describe("a fork module C refuses at the latest entry (the orchestrator's walk on d0763d1ea, fault 3)", () => {
  // Spec: on Bruno's release Run, Konrad's primary Fork led only to a refusal; Fork stays, as an earlier entry may need
  // nothing, but doesn't lead.
  it("keeps Fork in the header, never leading", () => {
    expect(threadActionLayout({ ...READER, forkAtLatestLacking: true })).toEqual({ actions: ["fork"], leading: null });
    expect(threadActionLayout(READER).leading).toBe("fork");
  });
});
