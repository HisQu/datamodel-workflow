import { useCallback, useEffect, useLayoutEffect, useMemo, useReducer, type ReactNode } from "react";
import * as accountsApi from "../api/accountsApi";
import { isAbortError } from "../api/http/httpClient";
import { isAnotherSessionSignedIn, listenForEndedSession, rememberSession, sessionNow } from "../api/http/sessionCredentials";
import { reportUiError, toUiError } from "../errors/uiError";
import { SessionContext, type SessionContextValue } from "./sessionContext";
import { runSignOutCleanups } from "./signOutCleanups";
import { INITIAL_SESSION_STATE, transitionSession } from "./sessionMachine";

export default function SessionProvider({ children }: { children: ReactNode }) {
  const [session, dispatch] = useReducer(transitionSession, INITIAL_SESSION_STATE);

  useEffect(() => {
    if (session.status !== "checking") {
      return;
    }
    const controller = new AbortController();
    accountsApi.readCurrentSession(controller.signal).then(
      (current) => {
        if (controller.signal.aborted) {
          return;
        }
        dispatch(current === null ? { type: "noSessionFound" } : { type: "sessionFound", session: current });
      },
      (caught: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        const error = toUiError(caught);
        reportUiError(error);
        dispatch({ type: "sessionCheckFailed", error });
      },
    );
    return () => {
      controller.abort();
    };
  }, [session.status]);

  // The HTTP client sends the signed-in session's CSRF token, and tells its answers from an
  // ended session's. A layout effect: it must run before any view's effect sends a request
  // in the new session.
  const signedInSession = session.status === "signedIn" ? session.session : null;
  useLayoutEffect(() => {
    rememberSession(signedInSession);
  }, [signedInSession]);

  useEffect(() => {
    listenForEndedSession(() => {
      dispatch({ type: "sessionEnded" });
    });
    return () => {
      listenForEndedSession(null);
    };
  }, []);

  const signIn = useCallback(async (credentials: accountsApi.SignInCredentials) => {
    const started = await accountsApi.startSession(credentials);
    dispatch({ type: "signedIn", session: started });
  }, []);

  const signedInUserId = session.status === "signedIn" ? session.session.account.userId : null;
  const signOut = useCallback(async () => {
    const signingOut = sessionNow();
    try {
      await accountsApi.endCurrentSession();
    } catch (caught) {
      // The session ended while signing out (another request's refusal came first, and the HTTP
      // client dropped this answer): what signing out asks for is done, so the account is forgotten.
      if (!isAbortError(caught)) throw caught;
    }
    // What features kept in this browser for this account goes with it (W-06).
    if (signedInUserId !== null) runSignOutCleanups(signedInUserId);
    // A sign-in in this tab overtook the sign-out: that session stays, and the caller doesn't go on as signed out.
    if (isAnotherSessionSignedIn(signingOut)) throw new DOMException("Another sign-in overtook this sign-out.", "AbortError");
    dispatch({ type: "signedOut" });
  }, [signedInUserId]);

  const retrySessionCheck = useCallback(() => {
    dispatch({ type: "retryRequested" });
  }, []);

  const value = useMemo<SessionContextValue>(
    () => ({ session, signIn, signOut, retrySessionCheck }),
    [session, signIn, signOut, retrySessionCheck],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
