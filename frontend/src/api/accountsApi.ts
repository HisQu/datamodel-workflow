import { rejectUntilAvailable } from "../errors/uiError";

/**
 * Accounts (module A, FR-ACCESS-1): the typed seam the session and the sign-in screens use.
 *
 * The v2 accounts API is being built. Until it is, every operation rejects with
 * `featureUnavailable` ("coming in milestone M1"), and the session reports
 * `accountsUnavailable`. Wiring it means replacing these bodies with `requestJson` calls;
 * no caller changes.
 */

export interface SignedInAccount {
  readonly accountId: string;
  readonly displayName: string;
  readonly email: string;
  readonly emailVerified: boolean;
}

export interface SignInCredentials {
  /** Email address or user name. */
  readonly login: string;
  readonly password: string;
}

export interface AccountRegistration {
  readonly displayName: string;
  readonly email: string;
  readonly password: string;
}

/** The account of the current browser session, or `null` when nobody is signed in. */
export function readCurrentAccount(): Promise<SignedInAccount | null> {
  return rejectUntilAvailable("accounts");
}

export function signIn(_credentials: SignInCredentials): Promise<SignedInAccount> {
  return rejectUntilAvailable("accounts");
}

export function signOut(): Promise<void> {
  return rejectUntilAvailable("accounts");
}

export function registerAccount(_registration: AccountRegistration): Promise<void> {
  return rejectUntilAvailable("accounts");
}

export function requestEmailVerification(_email: string): Promise<void> {
  return rejectUntilAvailable("accounts");
}

export function confirmEmailVerification(_token: string): Promise<void> {
  return rejectUntilAvailable("accounts");
}

export function requestPasswordReset(_email: string): Promise<void> {
  return rejectUntilAvailable("accounts");
}

export function confirmPasswordReset(_token: string, _newPassword: string): Promise<void> {
  return rejectUntilAvailable("accounts");
}
