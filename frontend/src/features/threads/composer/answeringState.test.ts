import { describe, expect, it } from "vitest";
import { describeComposer, isTurnOpen, type ComposerFacts } from "./answeringState";

const LIVE_AND_IDLE: ComposerFacts = {
  threadState: "live",
  viewerIsHost: true,
  servesParticipants: false,
  connectorAttached: true,
  connectorOnline: true,
  routeChosen: true,
  openTurnState: undefined,
  openTurnAwaitsApproval: false,
  openTurnWaitsForSlot: false,
};

const outlook = (changes: Partial<ComposerFacts>) => describeComposer({ ...LIVE_AND_IDLE, ...changes });

describe("composer answering state", () => {
  it("needs no word when the agent takes the message at once", () => {
    expect(outlook({})).toEqual({ availability: { canWrite: true }, agentOutlook: null, agentBusy: false });
  });

  it("queues a message while the agent works", () => {
    for (const state of ["queued", "dispatched", "running", "cancelling", null] as const) {
      expect(outlook({ openTurnState: state })).toMatchObject({ agentOutlook: "joinsNextTurn", agentBusy: true });
    }
  });

  it("says a message waits for a tool's approval, not for a working agent (TR-B1-01)", () => {
    expect(outlook({ openTurnState: "queued", openTurnAwaitsApproval: true })).toMatchObject({ agentOutlook: "joinsAfterApproval", agentBusy: true });
    // A turn waiting for a free slot on the host's PC has not started: no agent works yet (X-2).
    expect(outlook({ openTurnState: "queued", openTurnWaitsForSlot: true })).toMatchObject({ agentOutlook: "joinsAfterSlot", agentBusy: true });
  });

  it("treats a finished turn as no open turn", () => {
    expect(isTurnOpen("completed")).toBe(false);
    expect(outlook({ openTurnState: "failed" })).toMatchObject({ agentOutlook: null, agentBusy: false });
  });

  it("waits for the host's connector when the Thread is not live on one", () => {
    expect(outlook({ connectorOnline: false }).agentOutlook).toBe("waitsForHost");
    expect(outlook({ connectorAttached: false, connectorOnline: false }).agentOutlook).toBe("waitsForHost");
    expect(outlook({ threadState: "saved" }).agentOutlook).toBe("waitsForHost");
  });

  it("asks for a route before anything else the agent needs", () => {
    expect(outlook({ routeChosen: false, connectorOnline: false }).agentOutlook).toBe("needsRoute");
  });

  it("runs a participant's message on their own agent: never on the host's PC (R2)", () => {
    expect(outlook({ viewerIsHost: false }).agentOutlook).toBe("runsWhenYouHost");
    expect(outlook({ viewerIsHost: false, servesParticipants: true }).agentOutlook).toBeNull();
    expect(outlook({ viewerIsHost: false, servesParticipants: true, openTurnState: "running" }).agentOutlook).toBe("joinsNextTurn");
  });

  it("lets only the host write while saved, and nobody once closed", () => {
    expect(outlook({ threadState: "saved", viewerIsHost: false })).toMatchObject({ availability: { canWrite: false, reason: "savedNotHost" }, agentOutlook: null });
    expect(outlook({ threadState: "closed" }).availability).toEqual({ canWrite: false, reason: "closed" });
  });
});
