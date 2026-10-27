import { describe, expect, it } from "vitest";
import { threadActionLayout, type ThreadActionFacts } from "./threadActionLayout";

const HOST_SAVED: ThreadActionFacts = {
  state: "saved",
  viewerIsHost: true,
  mayWrite: true,
  mayFork: true,
  maySaveAsWorkflow: true,
  mayRunOnManyDocuments: false,
};
const HOST_LIVE: ThreadActionFacts = { ...HOST_SAVED, state: "live" };
const READER_SAVED: ThreadActionFacts = { ...HOST_SAVED, viewerIsHost: false, mayWrite: false, maySaveAsWorkflow: false };

describe("the header's primary action", () => {
  it.each<[string, ThreadActionFacts, ReturnType<typeof threadActionLayout>["primary"]]>([
    // F55: where the Thread runs is its hosting line's, not the header's actions.
    ["a saved Thread's host runs it from the hosting line, not here", HOST_SAVED, null],
    ["a live Thread's steps run from the current step, not the header", HOST_LIVE, null],
    ["a closed Thread's host reopens it", { ...HOST_SAVED, state: "closed", mayWrite: false }, { kind: "reopen" }],
    ["a closed Thread offers others nothing", { ...READER_SAVED, state: "closed" }, null],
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
  // The agent is changed on the header's hosting line (F55), not here.
  it("holds every host action except the one that leads", () => {
    expect(threadActionLayout(HOST_SAVED).menu).toEqual(["handOff", "saveAsWorkflow", "close"]);
    expect(threadActionLayout({ ...HOST_LIVE, mayRunOnManyDocuments: true }).menu).toEqual([
      "goOffline",
      "handOff",
      "saveAsWorkflow",
      "runOnManyDocuments",
      "close",
    ]);
  });

  it("offers a reader only what members may do", () => {
    expect(threadActionLayout(READER_SAVED).menu).toEqual([]);
    expect(threadActionLayout({ ...READER_SAVED, maySaveAsWorkflow: true }).menu).toEqual(["saveAsWorkflow"]);
  });

  it("offers nothing twice on a closed Thread", () => {
    expect(threadActionLayout({ ...HOST_SAVED, state: "closed" }).menu).toEqual(["saveAsWorkflow"]);
  });
});
