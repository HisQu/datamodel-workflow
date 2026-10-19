import { useCallback, useEffect, useMemo, useReducer, type ReactNode } from "react";
import * as accountsApi from "../api/accountsApi";
import { reportUiError, toUiError } from "../errors/uiError";
import { SessionContext, type SessionContextValue } from "./sessionContext";
import { INITIAL_SESSION_STATE, transitionSession } from "./sessionMachine";

export default function SessionProvider({ children }: { children: ReactNode }) {
  const [session, dispatch] = useReducer(transitionSession, INITIAL_SESSION_STATE);

  useEffect(() => {
    if (session.status !== "checking") {
      return;
    }
    let cancelled = false;
    accountsApi.readCurrentAccount().then(
      (account) => {
        if (!cancelled) {
          dispatch(account === null ? { type: "noSessionFound" } : { type: "sessionFound", account });
        }
      },
      (caught: unknown) => {
        if (cancelled) {
          return;
        }
        const error = toUiError(caught);
        if (error.kind === "featureUnavailable") {
          dispatch({ type: "accountsReportedUnavailable", milestone: error.milestone });
          return;
        }
        reportUiError(error);
        dispatch({ type: "sessionCheckFailed", error });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [session.status]);

  const signIn = useCallback(async (credentials: accountsApi.SignInCredentials) => {
    const account = await accountsApi.signIn(credentials);
    dispatch({ type: "signedIn", account });
  }, []);

  const signOut = useCallback(async () => {
    await accountsApi.signOut();
    dispatch({ type: "signedOut" });
  }, []);

  const retrySessionCheck = useCallback(() => {
    dispatch({ type: "retryRequested" });
  }, []);

  const value = useMemo<SessionContextValue>(
    () => ({ session, signIn, signOut, retrySessionCheck }),
    [session, signIn, signOut, retrySessionCheck],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
