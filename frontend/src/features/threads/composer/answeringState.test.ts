import { describe, expect, it } from "vitest";
import type { ActionDecision, ViewerRefusal } from "../page/viewerActions";
import { describeComposer, type ComposerFacts } from "./answeringState";

/** Module C's decision as served: allowed, or refused with why. */
const decided = (refusal: ViewerRefusal | null): ActionDecision => ({
  allowed: refusal === null,
  refusal,
  concern: refusal === null ? null : "viewer",
  remedy: null,
  source: null,
});

const LIVE_AND_IDLE: ComposerFacts = {
  threadState: "live",
  posting: decided(null),
  replying: decided(null),
  connectorAttached: true,
  connectorOnline: true,
  routeChosen: true,
  routeUnavailableBecause: null,
  turnOpen: false,
  openTurnAwaitsApproval: false,
  openTurnWaitsForSlot: false,
};

const outlook = (changes: Partial<ComposerFacts>) => describeComposer({ ...LIVE_AND_IDLE, ...changes });

describe("composer answering state", () => {
  it("queues a message while the agent works", () => {
    expect(outlook({ turnOpen: true })).toMatchObject({ agentOutlook: "joinsNextTurn", agentBusy: true });
    // needs no word when the agent takes the message at once.
    expect(outlook({})).toEqual({ availability: { canWrite: true }, agentOutlook: null, agentBusy: false });
  });

  it("says a message waits for a tool's approval, not for a working agent (TR-B1-01)", () => {
    expect(outlook({ turnOpen: true, openTurnAwaitsApproval: true })).toMatchObject({
      agentOutlook: "joinsAfterApproval",
      agentBusy: true,
    });
    // A turn waiting for a free slot on the host's PC has not started: no agent works yet (X-2).
    expect(outlook({ turnOpen: true, openTurnWaitsForSlot: true })).toMatchObject({
      agentOutlook: "joinsAfterSlot",
      agentBusy: true,
    });
  });

  it("waits for the host's connector when the Thread is not live on one", () => {
    expect(outlook({ connectorOnline: false }).agentOutlook).toBe("waitsForHost");
    expect(outlook({ connectorAttached: false, connectorOnline: false }).agentOutlook).toBe("waitsForHost");
    expect(outlook({ threadState: "saved" }).agentOutlook).toBe("waitsForHost");
  });

  // Spec: CP-11, Q-93, SOT-06a: module C's answer for the Run's route, so the composer says what dispatch would do.
  it("says the host's connector can't run the Run's route, for module C's reason", () => {
    for (const reason of ["no_key", "blocked", "not_logged_in", "model_unavailable"] as const) {
      expect(outlook({ routeUnavailableBecause: reason }).agentOutlook).toEqual({ cannotRun: reason });
      expect(outlook({ routeUnavailableBecause: reason, turnOpen: true }).agentOutlook).toEqual({ cannotRun: reason });
    }
    // Offline, the connector's report may be old: it waits for the host first.
    expect(outlook({ routeUnavailableBecause: "blocked", connectorOnline: false }).agentOutlook).toBe("waitsForHost");
  });

  it("asks for a route before anything else the agent needs", () => {
    expect(outlook({ routeChosen: false, connectorOnline: false }).agentOutlook).toBe("needsRoute");
  });

  it("runs a participant's message on their own agent: never on the host's PC (R2)", () => {
    // Module C refuses the participant's reply on the host's PC with `not_own_route`, even while a turn is open.
    expect(outlook({ replying: decided("not_own_route") }).agentOutlook).toBe("runsWhenYouHost");
    expect(outlook({ replying: decided("not_own_route"), turnOpen: true }).agentOutlook).toBe("runsWhenYouHost");
    // On a server host it runs: only the open turn holds it back.
    expect(outlook({ replying: decided("turn_open"), turnOpen: true }).agentOutlook).toBe("joinsNextTurn");
  });

  it("says why the viewer may not write, as module C decides it (T-8; X01)", () => {
    expect(outlook({ posting: decided("saved_not_host") })).toMatchObject({
      availability: { canWrite: false, reason: "savedNotHost" },
      agentOutlook: null,
    });
    expect(outlook({ posting: decided("closed") }).availability).toEqual({ canWrite: false, reason: "closed" });
    // X01: a reader without COMMENT, whom the web used to offer writing in a live Run; module A's code since GS-8.
    expect(outlook({ posting: decided("missing_permission") }).availability).toEqual({
      canWrite: false,
      reason: "missingPermission",
    });
  });
});
