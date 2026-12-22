import { createContext, useContext } from "react";
import type { SignInCredentials } from "../api/accountsApi";
import type { SessionState } from "./sessionMachine";

export interface SessionContextValue {
  readonly session: SessionState;
  /**
   * Waits for a sign-out still under way; rejects with `UiErrorException`; the session changes only on success.
   * While a sign-in runs or the tab holds a session it sends nothing and rejects with `signInRefused` (#339).
   */
  readonly signIn: (credentials: SignInCredentials) => Promise<void>;
  readonly signOut: () => Promise<void>;
  readonly retrySessionCheck: () => void;
  /** The server's answer to renaming `userId`: the signed-in account shows the new name (#338). */
  readonly accountRenamed: (userId: string, displayName: string) => void;
}

export const SessionContext = createContext<SessionContextValue | null>(null);

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (value === null) {
    throw new Error("useSession must be used inside SessionProvider.");
  }
  return value;
}

/** The signed-in account's user ID; `null` while signed out, or outside a session (a component on its own). */
export function useSignedInUserId(): string | null {
  const value = useContext(SessionContext);
  return value?.session.status === "signedIn" ? value.session.session.account.userId : null;
}
