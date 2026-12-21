import type { BrowserSession } from "../api/accountsApi";
import { decisionOn, unlisted, type AccessRefusal, type Decision } from "../api/access/decisions";
import type { PermittedAction } from "../api/permittedActions";
import type { SignInRefusal, UiError } from "../errors/uiError";
import { defineStateMachine, type TransitionTable } from "../shared/state/stateMachine";

/**
 * Who is using the web app: the browser's cookie session (`docs/components/accounts.md`).
 *
 * `expired` is a session that ended while the app was open (its lifetime ran out, or it
 * was ended elsewhere): the server answered `authentication_required`. The app then asks
 * the user to sign in again instead of failing pane by pane.
 *
 * `signingIn` is a sign-in this tab sent and the server has not answered: the only state a
 * started session is adopted from (#339). It holds no session, so the tab names none, and
 * `resume` is where a failed sign-in goes back to.
 *
 * Every `checking` state still current when React commits is one session check: the provider
 * starts exactly one for it and drops its answer once the state has moved on. A `checking` state
 * superseded before a commit sends none; the last one decides.
 */
export type SessionState =
  | { readonly status: "checking" }
  | { readonly status: "checkFailed"; readonly error: UiError }
  | { readonly status: "signedOut" }
  | { readonly status: "signingIn"; readonly resume: SignInResume }
  | { readonly status: "signedIn"; readonly session: BrowserSession }
  | { readonly status: "expired" };

/** The states a sign-in may start from: the tab holds no session there, so it cannot take another account's. */
type SignInResume = Extract<SessionState, { status: "checking" | "checkFailed" | "signedOut" | "expired" }>;

export type SessionEvent =
  | { readonly type: "sessionFound"; readonly session: BrowserSession }
  | { readonly type: "noSessionFound" }
  | { readonly type: "sessionCheckFailed"; readonly error: UiError }
  | { readonly type: "retryRequested" }
  | { readonly type: "signInStarted" }
  | { readonly type: "signInFailed" }
  | { readonly type: "signedIn"; readonly session: BrowserSession }
  | { readonly type: "signedOut" }
  | { readonly type: "sessionEnded" }
  /** The server renamed the account `userId` (F82): its answer, which may come late. */
  | { readonly type: "accountRenamed"; readonly userId: string; readonly displayName: string };

export const INITIAL_SESSION_STATE: SessionState = { status: "checking" };

/**
 * `sessionEnded` comes from any request answered `authentication_required`. Only a signed-in
 * session can end; in every other state it is a late or expected answer (the session check
 * itself, a request still running after sign-out) and changes nothing.
 */
const keepState = <S extends SessionState>(state: S): S => state;

/**
 * A sign-in starts only where the tab holds no session (accounts.md, Browser-session binding: a tab signs in from
 * missing, other or ended). Started during the session check, it supersedes the check: the person's own sign-in wins.
 */
const startSignIn = (state: SignInResume): SessionState => ({ status: "signingIn", resume: state });

/**
 * A rename changes only the signed-in account's name. A late answer, after a sign-out or
 * another account's sign-in, changes nothing (#338).
 */
const renamed = (
  state: Extract<SessionState, { status: "signedIn" }>,
  event: Extract<SessionEvent, { type: "accountRenamed" }>,
): SessionState => {
  const { account } = state.session;
  if (account.userId !== event.userId) return state;
  return { ...state, session: { ...state.session, account: { ...account, displayName: event.displayName } } };
};

const SESSION_TRANSITIONS: TransitionTable<SessionState, SessionEvent> = {
  checking: {
    accountRenamed: keepState,
    sessionFound: (_state, event) => ({ status: "signedIn", session: event.session }),
    noSessionFound: () => ({ status: "signedOut" }),
    sessionCheckFailed: (_state, event) => ({ status: "checkFailed", error: event.error }),
    signInStarted: startSignIn,
    sessionEnded: keepState,
  },
  checkFailed: {
    accountRenamed: keepState,
    retryRequested: () => ({ status: "checking" }),
    signInStarted: startSignIn,
    sessionEnded: keepState,
  },
  signedOut: {
    accountRenamed: keepState,
    signInStarted: startSignIn,
    sessionEnded: keepState,
  },
  signingIn: {
    // A rename's late answer belongs to an account this tab no longer holds.
    accountRenamed: keepState,
    signedIn: (_state, event) => ({ status: "signedIn", session: event.session }),
    // Back where it started; to the check as a new one, since the superseded check's answer was dropped.
    signInFailed: (state) => (state.resume.status === "checking" ? { status: "checking" } : state.resume),
    // The superseded session check's answer, if it came before the check was dropped, changes nothing.
    sessionFound: keepState,
    noSessionFound: keepState,
    sessionCheckFailed: keepState,
    sessionEnded: keepState,
  },
  signedIn: {
    accountRenamed: renamed,
    signedOut: () => ({ status: "signedOut" }),
    sessionEnded: () => ({ status: "expired" }),
    // The session check's late answer, after a sign-in that completed first, changes nothing.
    sessionFound: keepState,
    noSessionFound: keepState,
    sessionCheckFailed: keepState,
  },
  expired: {
    accountRenamed: keepState,
    signInStarted: startSignIn,
    signedOut: () => ({ status: "signedOut" }),
    sessionEnded: keepState,
  },
};

export const transitionSession = defineStateMachine<SessionState, SessionEvent>("session", SESSION_TRANSITIONS);

/**
 * Why a sign-in may not start in this state, or `null` where it may: the one place that says so (#339). A second
 * sign-in while one runs, or one while the tab holds a session, would leave the tab's session and the browser's
 * cookie belonging to different people. The refusal names only the tab's own account.
 */
export function signInRefusalIn(state: SessionState): SignInRefusal | null {
  switch (state.status) {
    case "signingIn":
      return { reason: "signInRunning" };
    case "signedIn":
      return { reason: "alreadySignedIn", email: state.session.account.email };
    case "checking":
    case "checkFailed":
    case "signedOut":
    case "expired":
      return null;
  }
}

/** Whether the app's working sections may open in this state. */
export function sessionAllowsAppAccess(state: SessionState): state is Extract<SessionState, { status: "signedIn" }> {
  return state.status === "signedIn";
}

/** The CSRF token unsafe requests must carry in this state, if any. */
export function csrfTokenOf(state: SessionState): string | null {
  return state.status === "signedIn" ? state.session.csrfToken : null;
}

/** The signed-in account's decision on the installation action `action` (SOT-02); signed out, nothing is offered. */
export function sessionDecision(state: SessionState, action: PermittedAction): Decision<AccessRefusal> {
  return state.status === "signedIn" ? decisionOn(state.session.decisions, action, null) : unlisted(null);
}
