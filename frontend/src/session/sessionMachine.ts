import type { SignedInAccount } from "../api/accountsApi";
import type { UiError } from "../errors/uiError";
import type { Milestone } from "../milestones/plannedFeatures";
import { defineStateMachine } from "../shared/state/stateMachine";

/**
 * Who is using the web app. `accountsUnavailable` exists only while the v2 accounts API is
 * not served yet: the app then opens without sign-in and says so, instead of pretending
 * a session exists.
 */
export type SessionState =
  | { readonly status: "checking" }
  | { readonly status: "checkFailed"; readonly error: UiError }
  | { readonly status: "signedOut" }
  | { readonly status: "signedIn"; readonly account: SignedInAccount }
  | { readonly status: "accountsUnavailable"; readonly milestone: Milestone };

export type SessionEvent =
  | { readonly type: "sessionFound"; readonly account: SignedInAccount }
  | { readonly type: "noSessionFound" }
  | { readonly type: "accountsReportedUnavailable"; readonly milestone: Milestone }
  | { readonly type: "sessionCheckFailed"; readonly error: UiError }
  | { readonly type: "retryRequested" }
  | { readonly type: "signedIn"; readonly account: SignedInAccount }
  | { readonly type: "signedOut" };

export const INITIAL_SESSION_STATE: SessionState = { status: "checking" };

export const transitionSession = defineStateMachine<SessionState, SessionEvent>("session", {
  checking: {
    sessionFound: (_state, event) => ({ status: "signedIn", account: event.account }),
    noSessionFound: () => ({ status: "signedOut" }),
    accountsReportedUnavailable: (_state, event) => ({
      status: "accountsUnavailable",
      milestone: event.milestone,
    }),
    sessionCheckFailed: (_state, event) => ({ status: "checkFailed", error: event.error }),
  },
  checkFailed: {
    retryRequested: () => ({ status: "checking" }),
  },
  signedOut: {
    signedIn: (_state, event) => ({ status: "signedIn", account: event.account }),
  },
  signedIn: {
    signedOut: () => ({ status: "signedOut" }),
  },
  accountsUnavailable: {},
});

/** Whether the app's working sections may open in this state. */
export function sessionAllowsAppAccess(state: SessionState): boolean {
  return state.status === "signedIn" || state.status === "accountsUnavailable";
}
