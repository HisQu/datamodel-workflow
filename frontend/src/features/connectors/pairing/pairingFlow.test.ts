import { describe, expect, it } from "vitest";
import type { Connector, DeviceAuthorization } from "../../../api/connectorsApi";
import type { UiError } from "../../../errors/uiError";
import { IllegalStateTransitionError } from "../../../shared/state/stateMachine";
import { initialPairingState, transitionPairing, type PairingEvent, type PairingState } from "./pairingFlow";
import { parseUserCode, type UserCode } from "./userCode";

function userCode(text: string): UserCode {
  const parsed = parseUserCode(text);
  if (parsed.kind !== "valid") {
    throw new Error(`Not a user code: ${text}`);
  }
  return parsed.userCode;
}

const CODE = userCode("WDJB-MJHT");

const PENDING: DeviceAuthorization = {
  userCode: CODE,
  state: "pending",
  device: {
    label: "Fictional lab PC",
    platformOs: "win32",
    platformArch: "x64",
    connectorVersion: "0.1.0",
    keyFingerprint: "0000 1111 2222 3333 4444 5555 6666 7777",
  },
  createdAt: "2026-10-19T10:00:00Z",
  expiresAt: "2026-10-19T10:10:00Z",
};

const CONNECTOR: Connector = {
  connectorId: "connector-fictional",
  userId: "user-fictional",
  state: "active",
  name: PENDING.device.label,
  givenName: null,
  toolApproval: "automatic",
  switchedOffTools: [],
  device: PENDING.device,
  pairedAt: "2026-10-19T10:01:00Z",
  revokedAt: null,
};

function problem(code: string, details: Record<string, unknown> = {}): UiError {
  return {
    kind: "problem",
    problem: { type: "", title: "", status: 409, detail: "", instance: "", code, requestId: "", details },
  };
}

function run(state: PairingState, ...events: PairingEvent[]): PairingState {
  return events.reduce(transitionPairing, state);
}

const awaitingDecision = run(
  { status: "lookingUp", userCode: CODE },
  { type: "lookupSucceeded", authorization: PENDING },
);

describe("pairing flow", () => {
  it("looks up a well-formed code from the address at once, and asks for one otherwise", () => {
    expect(initialPairingState("wdjb mjht")).toEqual({ status: "lookingUp", userCode: CODE });
    expect(initialPairingState("WDJB")).toEqual({ status: "enteringCode" });
    expect(initialPairingState(null)).toEqual({ status: "enteringCode" });
  });

  it("offers a decision only for a pending code", () => {
    expect(awaitingDecision.status).toBe("awaitingDecision");
    const lookedUpDenied = run(
      { status: "lookingUp", userCode: CODE },
      { type: "lookupSucceeded", authorization: { ...PENDING, state: "denied" } },
    );
    expect(lookedUpDenied).toMatchObject({ status: "alreadyClosed", closedState: "denied" });
    expect(() => transitionPairing(lookedUpDenied, { type: "decisionStarted", decision: "approve" })).toThrow(
      IllegalStateTransitionError,
    );
  });

  it("approves once and keeps the new connector", () => {
    const approved = run(
      awaitingDecision,
      { type: "decisionStarted", decision: "approve" },
      { type: "approvalSucceeded", connector: CONNECTOR },
    );
    expect(approved).toEqual({
      status: "approved",
      authorization: { ...PENDING, state: "approved" },
      connector: CONNECTOR,
    });
    expect(() => transitionPairing(approved, { type: "decisionStarted", decision: "approve" })).toThrow(
      IllegalStateTransitionError,
    );
  });

  it("does not take a denial's answer for an approval", () => {
    const denying = run(awaitingDecision, { type: "decisionStarted", decision: "deny" });
    expect(() => transitionPairing(denying, { type: "approvalSucceeded", connector: CONNECTOR })).toThrow(
      IllegalStateTransitionError,
    );
    expect(transitionPairing(denying, { type: "denialSucceeded" })).toMatchObject({ status: "denied" });
  });

  it("shows a code decided or expired meanwhile as closed, not as an error", () => {
    const refused = run(
      awaitingDecision,
      { type: "decisionStarted", decision: "approve" },
      {
        type: "decisionFailed",
        error: problem("illegal_state_transition", { state_machine: "device_authorization", state: "expired" }),
      },
    );
    expect(refused).toMatchObject({
      status: "alreadyClosed",
      closedState: "expired",
      authorization: { state: "expired" },
    });
  });

  it("keeps other failed decisions open for another try", () => {
    const limited = run(
      awaitingDecision,
      { type: "decisionStarted", decision: "approve" },
      { type: "decisionFailed", error: problem("connector_limit_reached") },
    );
    expect(limited).toMatchObject({ status: "decisionFailed", decision: "approve" });
    expect(transitionPairing(limited, { type: "decisionStarted", decision: "deny" })).toMatchObject({
      status: "deciding",
      decision: "deny",
    });
    // keeps an unknown code so it can be looked up again.
    {
      const failed = run(
        { status: "lookingUp", userCode: CODE },
        { type: "lookupFailed", error: problem("resource_not_found", { resource_kind: "device_authorization" }) },
      );
      expect(failed).toMatchObject({ status: "lookupFailed", userCode: CODE });
      expect(transitionPairing(failed, { type: "otherCodeRequested" })).toEqual({ status: "enteringCode" });
    }
  });

  it("closes an open code when it expires, but lets a decision on its way finish", () => {
    expect(transitionPairing(awaitingDecision, { type: "codeExpired" })).toMatchObject({
      status: "alreadyClosed",
      closedState: "expired",
    });
    const deciding = run(awaitingDecision, { type: "decisionStarted", decision: "approve" });
    expect(transitionPairing(deciding, { type: "codeExpired" })).toBe(deciding);
  });
});
