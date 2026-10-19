import { describe, expect, it } from "vitest";
import { describeComposer, isTurnOpen, type ComposerFacts } from "./answeringState";

const LIVE_AND_IDLE: ComposerFacts = {
  threadState: "live",
  viewerIsHost: false,
  connectorAttached: true,
  connectorOnline: true,
  routeChosen: true,
  answeringPolicy: "addressed_or_step_due",
  openTurnState: undefined,
  draftAddressesAgent: true,
};

const outlook = (changes: Partial<ComposerFacts>) => describeComposer({ ...LIVE_AND_IDLE, ...changes });

describe("composer answering state", () => {
  it("says the agent answers an addressed message in a live, idle Thread", () => {
    expect(outlook({})).toEqual({ availability: { canWrite: true }, agentOutlook: "answersNow", agentBusy: false });
  });

  it("costs no model call for talk between people under the default policy", () => {
    expect(outlook({ draftAddressesAgent: false }).agentOutlook).toBe("notAddressed");
    expect(outlook({ draftAddressesAgent: false, answeringPolicy: "every_message" }).agentOutlook).toBe("answersNow");
  });

  it("queues a message while the agent works", () => {
    for (const state of ["queued", "dispatched", "running", "cancelling", null] as const) {
      expect(outlook({ openTurnState: state })).toMatchObject({ agentOutlook: "joinsNextTurn", agentBusy: true });
    }
  });

  it("treats a finished turn as no open turn", () => {
    expect(isTurnOpen("completed")).toBe(false);
    expect(outlook({ openTurnState: "failed" })).toMatchObject({ agentOutlook: "answersNow", agentBusy: false });
  });

  it("waits for the host's connector when the Thread is not live on one", () => {
    expect(outlook({ connectorOnline: false }).agentOutlook).toBe("waitsForHost");
    expect(outlook({ connectorAttached: false, connectorOnline: false }).agentOutlook).toBe("waitsForHost");
    expect(outlook({ threadState: "saved", viewerIsHost: true }).agentOutlook).toBe("waitsForHost");
  });

  it("asks for a route before anything else the agent needs", () => {
    expect(outlook({ routeChosen: false, connectorOnline: false }).agentOutlook).toBe("needsRoute");
  });

  it("lets only the host write while saved, and nobody once closed", () => {
    expect(outlook({ threadState: "saved" })).toMatchObject({ availability: { canWrite: false, reason: "savedNotHost" }, agentOutlook: null });
    expect(outlook({ threadState: "closed", viewerIsHost: true }).availability).toEqual({ canWrite: false, reason: "closed" });
  });
});
