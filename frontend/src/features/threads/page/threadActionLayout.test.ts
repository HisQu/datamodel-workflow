import { describe, expect, it } from "vitest";
import { nextDueStep, threadActionLayout, type ThreadActionFacts } from "./threadActionLayout";

const HOST_SAVED: ThreadActionFacts = {
  state: "saved",
  viewerIsHost: true,
  mayWrite: true,
  turnOpen: false,
  openHumanStepEntry: null,
  followedWorkflowProgress: { prepare: "done", annotate: "due", review: "not_due" },
  mayFork: true,
  maySaveAsWorkflow: true,
  mayRunOnManyDocuments: false,
};
const HOST_LIVE: ThreadActionFacts = { ...HOST_SAVED, state: "live" };
const READER_SAVED: ThreadActionFacts = { ...HOST_SAVED, viewerIsHost: false, mayWrite: false, maySaveAsWorkflow: false };

describe("the header's primary action", () => {
  it.each<[string, ThreadActionFacts, ReturnType<typeof threadActionLayout>["primary"]]>([
    ["a saved Thread's host goes live", HOST_SAVED, { kind: "goLive" }],
    ["a live Thread runs its next due step", HOST_LIVE, { kind: "runStep", stepKey: "annotate" }],
    ["a waiting human step comes first", { ...HOST_SAVED, openHumanStepEntry: 12 }, { kind: "answerHumanStep", entry: 12 }],
    ["nothing leads while a turn runs", { ...HOST_LIVE, turnOpen: true, openHumanStepEntry: 12 }, null],
    ["a closed Thread's host reopens it", { ...HOST_SAVED, state: "closed", mayWrite: false }, { kind: "reopen" }],
    ["a closed Thread offers others nothing", { ...READER_SAVED, state: "closed" }, null],
    ["a free live Thread has no step to run", { ...HOST_LIVE, followedWorkflowProgress: null }, null],
    ["a reader can't answer a human step", { ...READER_SAVED, openHumanStepEntry: 12 }, null],
  ])("%s", (_case, facts, primary) => {
    expect(threadActionLayout(facts).primary).toEqual(primary);
  });

  it("lets Fork lead for a viewer who can't write", () => {
    expect(threadActionLayout(READER_SAVED).forkLeads).toBe(true);
    expect(threadActionLayout(HOST_LIVE).forkLeads).toBe(false);
    expect(threadActionLayout({ ...READER_SAVED, mayFork: false }).forkLeads).toBe(false);
  });
});

describe("the More menu", () => {
  it("holds every host action except the one that leads", () => {
    expect(threadActionLayout(HOST_SAVED).menu).toEqual(["handOff", "saveAsWorkflow", "close"]);
    expect(threadActionLayout({ ...HOST_LIVE, mayRunOnManyDocuments: true }).menu).toEqual([
      "changeAgent",
      "goOffline",
      "handOff",
      "saveAsWorkflow",
      "runOnManyDocuments",
      "close",
    ]);
  });

  it("keeps Go live reachable when something else leads", () => {
    expect(threadActionLayout({ ...HOST_SAVED, openHumanStepEntry: 3 }).menu).toContain("goLive");
  });

  it("offers a reader only what members may do", () => {
    expect(threadActionLayout(READER_SAVED).menu).toEqual([]);
    expect(threadActionLayout({ ...READER_SAVED, maySaveAsWorkflow: true }).menu).toEqual(["saveAsWorkflow"]);
  });

  it("offers nothing twice on a closed Thread", () => {
    expect(threadActionLayout({ ...HOST_SAVED, state: "closed" }).menu).toEqual(["saveAsWorkflow"]);
  });
});

it("finds the first due step in the Workflow's order", () => {
  expect(nextDueStep({ a: "done", b: "skipped", c: "due", d: "due" })).toBe("c");
  expect(nextDueStep({ a: "done", b: "in_progress" })).toBeNull();
});
