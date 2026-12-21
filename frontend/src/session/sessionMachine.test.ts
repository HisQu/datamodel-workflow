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
  signInRefusalIn,
  transitionSession,
  type SessionEvent,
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
const OTHER_SESSION: BrowserSession = {
  ...SESSION,
  account: { ...SESSION.account, userId: "fictional-other-user", email: "max@example.org" },
  sessionTag: "fictional-other-tag",
};
const SIGNED_IN: SessionState = { status: "signedIn", session: SESSION };
const SIGNED_OUT: SessionState = { status: "signedOut" };
const EXPIRED: SessionState = { status: "expired" };
const CHECK_FAILED: SessionState = { status: "checkFailed", error: { kind: "serverUnreachable" } };

/** One state of each status: the rows of the table. */
const STATES: Record<SessionState["status"], SessionState> = {
  checking: INITIAL_SESSION_STATE,
  checkFailed: CHECK_FAILED,
  signedOut: SIGNED_OUT,
  signingIn: { status: "signingIn", resume: SIGNED_OUT },
  signedIn: SIGNED_IN,
  expired: EXPIRED,
};

/** One event of each type: the columns. A Record, so an event added to the machine must be given its column here. */
const EVENTS: Record<SessionEvent["type"], SessionEvent> = {
  sessionFound: { type: "sessionFound", session: OTHER_SESSION },
  noSessionFound: { type: "noSessionFound" },
  sessionCheckFailed: { type: "sessionCheckFailed", error: { kind: "serverTimedOut" } },
  retryRequested: { type: "retryRequested" },
  signInStarted: { type: "signInStarted" },
  signInFailed: { type: "signInFailed" },
  signedIn: { type: "signedIn", session: OTHER_SESSION },
  signedOut: { type: "signedOut" },
  sessionEnded: { type: "sessionEnded" },
  accountRenamed: { type: "accountRenamed", userId: SESSION.account.userId, displayName: "Erika Umbenannt" },
};

type Cell = SessionState | "keep" | "throws";

/**
 * Spec: #339 design note, section 3, accepted 21 Dec: every state against every event. A tab signs in only where it
 * holds no session (accounts.md, Browser-session binding: from missing, other or ended), and adopts a session only
 * from the sign-in it started, so no tab ends with its session and the browser's cookie belonging to different people.
 */
const TABLE: Record<SessionState["status"], Record<SessionEvent["type"], Cell>> = {
  checking: {
    sessionFound: { status: "signedIn", session: OTHER_SESSION },
    noSessionFound: SIGNED_OUT,
    sessionCheckFailed: { status: "checkFailed", error: { kind: "serverTimedOut" } },
    retryRequested: "throws",
    // The person's own sign-in supersedes the check (sessionMachine's rule since Sol r1 S1, 30 Nov).
    signInStarted: { status: "signingIn", resume: { status: "checking" } },
    signInFailed: "throws",
    signedIn: "throws",
    signedOut: "throws",
    sessionEnded: "keep",
    accountRenamed: "keep",
  },
  checkFailed: {
    sessionFound: "throws",
    noSessionFound: "throws",
    sessionCheckFailed: "throws",
    retryRequested: INITIAL_SESSION_STATE,
    signInStarted: { status: "signingIn", resume: CHECK_FAILED },
    signInFailed: "throws",
    signedIn: "throws",
    signedOut: "throws",
    sessionEnded: "keep",
    accountRenamed: "keep",
  },
  signedOut: {
    sessionFound: "throws",
    noSessionFound: "throws",
    sessionCheckFailed: "throws",
    retryRequested: "throws",
    signInStarted: { status: "signingIn", resume: SIGNED_OUT },
    signInFailed: "throws",
    signedIn: "throws",
    signedOut: "throws",
    sessionEnded: "keep",
    accountRenamed: "keep",
  },
  signingIn: {
    // A superseded check's answer that came before the check was dropped.
    sessionFound: "keep",
    noSessionFound: "keep",
    sessionCheckFailed: "keep",
    retryRequested: "throws",
    signInStarted: "throws",
    signInFailed: SIGNED_OUT,
    signedIn: { status: "signedIn", session: OTHER_SESSION },
    signedOut: "throws",
    sessionEnded: "keep",
    accountRenamed: "keep",
  },
  signedIn: {
    sessionFound: "keep",
    noSessionFound: "keep",
    sessionCheckFailed: "keep",
    retryRequested: "throws",
    signInStarted: "throws",
    signInFailed: "throws",
    signedIn: "throws",
    signedOut: SIGNED_OUT,
    sessionEnded: EXPIRED,
    accountRenamed: {
      status: "signedIn",
      session: { ...SESSION, account: { ...SESSION.account, displayName: "Erika Umbenannt" } },
    },
  },
  expired: {
    sessionFound: "throws",
    noSessionFound: "throws",
    sessionCheckFailed: "throws",
    retryRequested: "throws",
    signInStarted: { status: "signingIn", resume: EXPIRED },
    signInFailed: "throws",
    signedIn: "throws",
    signedOut: SIGNED_OUT,
    sessionEnded: "keep",
    accountRenamed: "keep",
  },
};

const PAIRS = Object.entries(TABLE).flatMap(([status, row]) =>
  Object.entries(row).map(([type, cell]) => ({ status, type, cell })),
) as { status: SessionState["status"]; type: SessionEvent["type"]; cell: Cell }[];

describe("session state machine", () => {
  it("starts by checking for a session", () => {
    expect(INITIAL_SESSION_STATE).toEqual({ status: "checking" });
  });

  it.each(PAIRS)("$status + $type: $cell", ({ status, type, cell }) => {
    const state = STATES[status];
    const event = EVENTS[type];
    if (cell === "throws") expect(() => transitionSession(state, event)).toThrow(IllegalStateTransitionError);
    else if (cell === "keep") expect(transitionSession(state, event)).toBe(state);
    else expect(transitionSession(state, event)).toEqual(cell);
  });

  // Spec: the orchestrator's answer of 21 Dec to the #339 note: a failed sign-in goes back where it came from, by one
  // rule for every state it may start from; from the check, the tab checks again.
  it.each([INITIAL_SESSION_STATE, CHECK_FAILED, SIGNED_OUT, EXPIRED])(
    "a failed sign-in from $status goes back there",
    (from) => {
      const signingIn = transitionSession(from, { type: "signInStarted" });
      expect(transitionSession(signingIn, { type: "signInFailed" })).toEqual(from);
    },
  );

  // Spec: each `checking` state current at a commit is one session check (the contract at SessionState, #339 B1): a failed sign-in
  // that superseded the check goes back to a new check, never to the one whose answer was dropped.
  it("goes back to a new check after a failed sign-in that superseded the check", () => {
    const signingIn = transitionSession(INITIAL_SESSION_STATE, { type: "signInStarted" });
    expect(transitionSession(signingIn, { type: "signInFailed" })).not.toBe(INITIAL_SESSION_STATE);
  });

  // Spec: #339, the provider's rule: a sign-in's answer always finds the state it was started for, because nothing
  // else moves the tab out of signingIn: every other event keeps that very state or is refused.
  it("signingIn is left only by its own answer", () => {
    const others = Object.entries(TABLE.signingIn).filter(([type]) => type !== "signedIn" && type !== "signInFailed");
    expect(others.every(([, cell]) => cell === "keep" || cell === "throws")).toBe(true);
  });

  // Spec: #339: the refusal is named in one place, for exactly the states with no sign-in edge, and names only the
  // tab's own account.
  it.each(Object.values(STATES))("refuses a sign-in in $status exactly where none may start", (state) => {
    const starts = TABLE[state.status].signInStarted !== "throws";
    expect(signInRefusalIn(state) === null).toBe(starts);
  });

  it("says why: a sign-in runs, or the tab is signed in as its own account", () => {
    expect(signInRefusalIn(STATES.signingIn)).toEqual({ reason: "signInRunning" });
    expect(signInRefusalIn(SIGNED_IN)).toEqual({ reason: "alreadySignedIn", email: "erika@example.org" });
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
    for (const state of [SIGNED_OUT, EXPIRED, INITIAL_SESSION_STATE, STATES.signingIn]) {
      expect(sessionAllowsAppAccess(state)).toBe(false);
      expect(csrfTokenOf(state)).toBeNull();
      expect(isAllowed(sessionDecision(state, "create_project"))).toBe(false);
    }
  });
});
