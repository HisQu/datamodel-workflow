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
  toAgent: true,
};

const outlook = (changes: Partial<ComposerFacts>) => describeComposer({ ...LIVE_AND_IDLE, ...changes });

describe("composer answering state", () => {
  it("needs no word when the agent takes a message to it at once, or the message is to people (F56)", () => {
    expect(outlook({})).toEqual({ availability: { canWrite: true }, agentOutlook: null, agentBusy: false });
    expect(outlook({ toAgent: false }).agentOutlook).toBeNull();
    // Under "every message" a message to people still reaches the agent, so what delays it is said.
    expect(outlook({ toAgent: false, answeringPolicy: "every_message", connectorOnline: false }).agentOutlook).toBe("waitsForHost");
  });

  it("queues a message while the agent works", () => {
    for (const state of ["queued", "dispatched", "running", "cancelling", null] as const) {
      expect(outlook({ openTurnState: state })).toMatchObject({ agentOutlook: "joinsNextTurn", agentBusy: true });
    }
  });

  it("treats a finished turn as no open turn", () => {
    expect(isTurnOpen("completed")).toBe(false);
    expect(outlook({ openTurnState: "failed" })).toMatchObject({ agentOutlook: null, agentBusy: false });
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
