import { describe, expect, it } from "vitest";
import type { SignedInAccount } from "../api/accountsApi";
import { IllegalStateTransitionError } from "../shared/state/stateMachine";
import { INITIAL_SESSION_STATE, sessionAllowsAppAccess, transitionSession } from "./sessionMachine";

const ACCOUNT: SignedInAccount = {
  accountId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a",
  displayName: "Erika Beispiel",
  email: "erika@example.org",
  emailVerified: true,
};

describe("session state machine", () => {
  it("starts by checking for a session", () => {
    expect(INITIAL_SESSION_STATE).toEqual({ status: "checking" });
  });

  it("goes from checking to signed in, out, unavailable or failed", () => {
    expect(transitionSession(INITIAL_SESSION_STATE, { type: "sessionFound", account: ACCOUNT })).toEqual({
      status: "signedIn",
      account: ACCOUNT,
    });
    expect(transitionSession(INITIAL_SESSION_STATE, { type: "noSessionFound" })).toEqual({ status: "signedOut" });
    expect(
      transitionSession(INITIAL_SESSION_STATE, { type: "accountsReportedUnavailable", milestone: "M1" }),
    ).toEqual({ status: "accountsUnavailable", milestone: "M1" });
    expect(
      transitionSession(INITIAL_SESSION_STATE, { type: "sessionCheckFailed", error: { kind: "serverUnreachable" } }),
    ).toEqual({ status: "checkFailed", error: { kind: "serverUnreachable" } });
  });

  it("signs in and out", () => {
    const signedIn = transitionSession({ status: "signedOut" }, { type: "signedIn", account: ACCOUNT });
    expect(signedIn).toEqual({ status: "signedIn", account: ACCOUNT });
    expect(transitionSession(signedIn, { type: "signedOut" })).toEqual({ status: "signedOut" });
  });

  it("checks again after a failed check on request", () => {
    expect(
      transitionSession({ status: "checkFailed", error: { kind: "serverUnreachable" } }, { type: "retryRequested" }),
    ).toEqual({ status: "checking" });
  });

  it.each([
    ["sign-in while accounts are unavailable", { status: "accountsUnavailable", milestone: "M1" }, { type: "signedIn", account: ACCOUNT }],
    ["sign-out while signed out", { status: "signedOut" }, { type: "signedOut" }],
    ["a second check result", { status: "signedIn", account: ACCOUNT }, { type: "noSessionFound" }],
  ] as const)("rejects %s", (_case, state, event) => {
    expect(() => transitionSession(state, event)).toThrow(IllegalStateTransitionError);
  });

  it("opens the app only when signed in, or while accounts are not served yet", () => {
    expect(sessionAllowsAppAccess({ status: "signedIn", account: ACCOUNT })).toBe(true);
    expect(sessionAllowsAppAccess({ status: "accountsUnavailable", milestone: "M1" })).toBe(true);
    expect(sessionAllowsAppAccess({ status: "signedOut" })).toBe(false);
    expect(sessionAllowsAppAccess({ status: "checking" })).toBe(false);
  });
});
