import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import * as accountsApi from "../api/accountsApi";
import { isAbortError } from "../api/http/httpClient";
import {
  dropHandedOnSessionTag,
  handedOnSessionTag,
  listenForEndedSession,
  rememberSession,
} from "../api/http/sessionCredentials";
import { reportUiError, toUiError, UiErrorException } from "../errors/uiError";
import { SessionContext, type SessionContextValue } from "./sessionContext";
import { runSignOutCleanups } from "./signOutCleanups";
import {
  INITIAL_SESSION_STATE,
  signInRefusalIn,
  transitionSession,
  type SessionEvent,
  type SessionState,
} from "./sessionMachine";
import { mayReloadOutOfStep } from "./outOfStepReload";

export default function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<SessionState>(INITIAL_SESSION_STATE);
  const current = useRef<SessionState>(INITIAL_SESSION_STATE);
  // The session a browser entry handed this page on to, if any: the check names it (accounts.md, Browser-session binding).
  const [handedOn] = useState(() => handedOnSessionTag(window.location.search));

  /**
   * Moves the session machine. The HTTP client learns the new session at once (its CSRF token
   * and tag, `sessionCredentials`), before any view renders or sends a request in it: an
   * address built in the first signed-in render already names the session.
   */
  const apply = useCallback((event: SessionEvent) => {
    const next = transitionSession(current.current, event);
    current.current = next;
    rememberSession(next.status === "signedIn" ? next.session : null);
    setSession(next);
  }, []);

  // One session check per `checking` state (the contract at `SessionState`): keyed on the state, not its status, so a
  // new `checking` that follows another before any render still starts its own check; in any other state it returns.
  useEffect(() => {
    if (session.status !== "checking") {
      return;
    }
    const controller = new AbortController();
    accountsApi.readCurrentSession(controller.signal, handedOn).then(
      (found) => {
        if (controller.signal.aborted) {
          return;
        }
        dropHandedOnSessionTag();
        apply(found === null ? { type: "noSessionFound" } : { type: "sessionFound", session: found });
      },
      (caught: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        const error = toUiError(caught);
        reportUiError(error);
        apply({ type: "sessionCheckFailed", error });
      },
    );
    return () => {
      controller.abort();
    };
  }, [session, apply, handedOn]);

  useEffect(() => {
    listenForEndedSession((reason) => {
      // A request that named no session comes from a tab that doesn't know its own: loading
      // the page again asks the server which session the browser holds. Bounded across loads:
      // when the page already did, the person signs in again instead.
      if (reason === "untagged" && mayReloadOutOfStep(() => window.sessionStorage, Date.now()))
        window.location.reload();
      else apply({ type: "sessionEnded" });
    });
    return () => {
      listenForEndedSession(null);
    };
  }, [apply]);

  // The sign-out under way, if any. It runs once at a time: a second call gets the same one (#339 review B2). A
  // sign-in waits until all of it settled, its answer, cleanups and state change, so no late answer of the old
  // session can sign the new session out.
  const runningSignOut = useRef<Promise<void> | null>(null);
  const pendingSignOut = useRef<Promise<unknown>>(Promise.resolve());

  /**
   * Sends a sign-in only where the tab can adopt it (#339): the state is read and `signingIn` entered with no wait
   * between, so a second call sees the first, and a tab that holds a session never takes another's cookie.
   */
  const signIn = useCallback(
    async (credentials: accountsApi.SignInCredentials) => {
      await pendingSignOut.current;
      const refusal = signInRefusalIn(current.current);
      if (refusal !== null) throw new UiErrorException({ kind: "signInRefused", ...refusal });
      apply({ type: "signInStarted" });
      let started: accountsApi.BrowserSession;
      try {
        started = await accountsApi.startSession(credentials);
      } catch (caught) {
        apply({ type: "signInFailed" });
        throw caught;
      }
      apply({ type: "signedIn", session: started });
    },
    [apply],
  );

  const endSession = useCallback(async () => {
    // Where the machine has no sign-out (no session held, or a sign-in running), nothing is sent: this throws first.
    transitionSession(current.current, { type: "signedOut" });
    const signingOut = current.current.status === "signedIn" ? current.current.session.account.userId : null;
    try {
      await accountsApi.endCurrentSession();
    } catch (caught) {
      // The session ended while signing out (another request's refusal came first, and the HTTP
      // client dropped this answer): what signing out asks for is done, so the account is forgotten.
      if (!isAbortError(caught)) throw caught;
    }
    // What features kept in this browser for this account goes with it (W-06).
    if (signingOut !== null) runSignOutCleanups(signingOut);
    apply({ type: "signedOut" });
  }, [apply]);

  const signOut = useCallback((): Promise<void> => {
    if (runningSignOut.current !== null) return runningSignOut.current;
    const run = endSession();
    runningSignOut.current = run;
    const settled = () => {
      runningSignOut.current = null;
    };
    pendingSignOut.current = run.then(settled, settled);
    return run;
  }, [endSession]);

  const retrySessionCheck = useCallback(() => {
    apply({ type: "retryRequested" });
  }, [apply]);

  const value = useMemo<SessionContextValue>(
    () => ({ session, signIn, signOut, retrySessionCheck }),
    [session, signIn, signOut, retrySessionCheck],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
