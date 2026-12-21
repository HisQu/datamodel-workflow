import { describe, expect, it } from "vitest";
import { allowing } from "../api/access/decisionFixtures";
import { isAllowed } from "../api/access/decisions";
import type { BrowserSession } from "../api/accountsApi";
import { IllegalStateTransitionError } from "../shared/state/stateMachine";
import {
  csrfTokenOf,
  INITIAL_SESSION_STATE,
  sessionAllowsAppAccess,
  sessionDecision,
  transitionSession,
  type SessionState,
} from "./sessionMachine";

const SESSION: BrowserSession = {
  account: {
    userId: "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a",
    email: "erika@example.org",
    displayName: "Erika Beispiel",
    accountRole: "member",
  },
  csrfToken: "fictional-csrf-token",
  sessionTag: "fictional-session-tag",
  expiresAt: "2026-10-26T10:00:00Z",
  decisions: allowing(["create_project"]),
  listsEveryProject: false,
};
const SIGNED_IN: SessionState = { status: "signedIn", session: SESSION };

describe("session state machine", () => {
  it("starts by checking for a session", () => {
    expect(INITIAL_SESSION_STATE).toEqual({ status: "checking" });
  });

  it("expires a signed-in session the server reports as ended, and signs in again from there", () => {
    const expired = transitionSession(SIGNED_IN, { type: "sessionEnded" });
    expect(expired).toEqual({ status: "expired" });
    expect(transitionSession(expired, { type: "signedIn", session: SESSION })).toEqual(SIGNED_IN);
    expect(transitionSession(expired, { type: "signedOut" })).toEqual({ status: "signedOut" });
    // goes from checking to signed in, signed out or failed.
    expect(transitionSession(INITIAL_SESSION_STATE, { type: "sessionFound", session: SESSION })).toEqual(SIGNED_IN);
    expect(transitionSession(INITIAL_SESSION_STATE, { type: "noSessionFound" })).toEqual({ status: "signedOut" });
    expect(
      transitionSession(INITIAL_SESSION_STATE, { type: "sessionCheckFailed", error: { kind: "serverUnreachable" } }),
    ).toEqual({ status: "checkFailed", error: { kind: "serverUnreachable" } });
    // signs in and out.
    {
      const signedIn = transitionSession({ status: "signedOut" }, { type: "signedIn", session: SESSION });
      expect(signedIn).toEqual(SIGNED_IN);
      expect(transitionSession(signedIn, { type: "signedOut" })).toEqual({ status: "signedOut" });
    }
    // checks again after a failed check on request.
    expect(
      transitionSession({ status: "checkFailed", error: { kind: "serverUnreachable" } }, { type: "retryRequested" }),
    ).toEqual({ status: "checking" });
  });

  it.each([
    ["checking", INITIAL_SESSION_STATE],
    ["signed out", { status: "signedOut" }],
    ["expired", { status: "expired" }],
    ["check failed", { status: "checkFailed", error: { kind: "serverUnreachable" } }],
  ] as const)("ignores an ended-session answer while %s", (_case, state) => {
    expect(transitionSession(state, { type: "sessionEnded" })).toBe(state);
  });

  // Spec: Sol r1 S1 (session isolation, 30 Nov): the session check may answer after a sign-in that completed first; its
  // answer, whatever it says, leaves the signed-in session as it is.
  it.each([
    { type: "noSessionFound" },
    { type: "sessionFound", session: { ...SESSION, csrfToken: "fictional-other-token" } },
    { type: "sessionCheckFailed", error: { kind: "serverUnreachable" } },
  ] as const)("keeps a sign-in when the session check answers $type after it", (event) => {
    expect(transitionSession(SIGNED_IN, event)).toBe(SIGNED_IN);
  });

  it.each([
    ["sign-out while signed out", { status: "signedOut" }, { type: "signedOut" }],
    ["a retry while signed in", SIGNED_IN, { type: "retryRequested" }],
  ] as const)("rejects %s", (_case, state, event) => {
    expect(() => transitionSession(state, event)).toThrow(IllegalStateTransitionError);
  });

  // Spec: #338 (F82, "Name: edit in place"): a rename changes the signed-in account's name and nothing else; its answer
  // may come late, so in every other state, or for another account signed in meanwhile, it changes nothing.
  it("renames only the signed-in account, and only its name", () => {
    const renamed = transitionSession(SIGNED_IN, {
      type: "accountRenamed",
      userId: SESSION.account.userId,
      displayName: "Erika Umbenannt",
    });
    expect(renamed).toEqual({
      status: "signedIn",
      session: { ...SESSION, account: { ...SESSION.account, displayName: "Erika Umbenannt" } },
    });
    const otherAccount = { type: "accountRenamed", userId: "fictional-other-account", displayName: "X" } as const;
    expect(transitionSession(SIGNED_IN, otherAccount)).toBe(SIGNED_IN);
  });

  it.each([
    ["checking", INITIAL_SESSION_STATE],
    ["signed out", { status: "signedOut" }],
    ["expired", { status: "expired" }],
    ["check failed", { status: "checkFailed", error: { kind: "serverUnreachable" } }],
  ] as const)("ignores a rename's late answer while %s", (_case, state) => {
    const event = { type: "accountRenamed", userId: SESSION.account.userId, displayName: "Erika Umbenannt" } as const;
    expect(transitionSession(state, event)).toBe(state);
  });

  it("opens the app, sends a CSRF token and permits actions only when signed in", () => {
    expect(sessionAllowsAppAccess(SIGNED_IN)).toBe(true);
    expect(csrfTokenOf(SIGNED_IN)).toBe("fictional-csrf-token");
    expect(isAllowed(sessionDecision(SIGNED_IN, "create_project"))).toBe(true);
    // An action the session's decisions don't list isn't offered.
    expect(sessionDecision(SIGNED_IN, "manage_accounts")).toMatchObject({ concern: "state" });
    for (const state of [{ status: "signedOut" }, { status: "expired" }, INITIAL_SESSION_STATE] as const) {
      expect(sessionAllowsAppAccess(state)).toBe(false);
      expect(csrfTokenOf(state)).toBeNull();
      expect(isAllowed(sessionDecision(state, "create_project"))).toBe(false);
    }
  });
});
