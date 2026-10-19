import { isProblemWithCode, rejectUntilAvailable, toUiError } from "../errors/uiError";
import { enumMembers, type ApiSchema } from "./apiSchema";
import { jsonBody, requestJson, requestWithoutContent } from "./http/httpClient";
import { readBoolean, readObject, readOneOf, readString, type JsonObject } from "./http/jsonDecoding";

/**
 * Accounts (module A, FR-ACCESS-1; `docs/components/accounts.md`): first-administrator setup,
 * invitations, and the browser's cookie session. Routes: `server/src/dmw/api/routes/accounts/`.
 */

export type AccountRole = ApiSchema<"AccountRole">;

export interface SignedInAccount {
  readonly userId: string;
  readonly email: string;
  readonly displayName: string;
  readonly accountRole: AccountRole;
}

/** A cookie session as the server reports it. */
export interface BrowserSession {
  readonly account: SignedInAccount;
  /** Sent as `X-CSRF-Token` on every unsafe request of this session. */
  readonly csrfToken: string;
  /** ISO 8601. The session ends then; there is no refresh. */
  readonly expiresAt: string;
}

export interface SignInCredentials {
  readonly email: string;
  readonly password: string;
}

export interface FirstAdministratorSetup {
  readonly setupToken: string;
  readonly email: string;
  readonly displayName: string;
  readonly password: string;
}

export interface InvitationAcceptance {
  readonly acceptanceToken: string;
  readonly displayName: string;
  readonly password: string;
}

const ACCOUNT_ROLES = enumMembers<AccountRole>({ administrator: true, member: true });

/** Whether this installation still waits for its first administrator. */
export function readFirstAdministratorSetupOpen(signal?: AbortSignal): Promise<boolean> {
  return requestJson({
    method: "GET",
    path: "/accounts/first-administrator",
    signal,
    decodeResponse: (body) => readBoolean(readObject(body, "first-administrator status"), "setup_open"),
  });
}

/** Create the first administrator with the setup token from the server's configuration. */
export function setUpFirstAdministrator(setup: FirstAdministratorSetup): Promise<SignedInAccount> {
  const body = {
    setup_token: setup.setupToken,
    email: setup.email,
    display_name: setup.displayName,
    password: setup.password,
  } satisfies ApiSchema<"FirstAdministratorSetupBody">;
  return requestJson({
    method: "POST",
    path: "/accounts/first-administrator",
    body: jsonBody(body),
    decodeResponse: (response) => decodeUser(readObject(response, "user")),
  });
}

/** Accept an invitation: creates the account (and its project membership). */
export function acceptInvitation(acceptance: InvitationAcceptance): Promise<SignedInAccount> {
  const body = {
    acceptance_token: acceptance.acceptanceToken,
    display_name: acceptance.displayName,
    password: acceptance.password,
  } satisfies ApiSchema<"InvitationAcceptanceBody">;
  return requestJson({
    method: "POST",
    path: "/accounts/invitations/acceptance",
    body: jsonBody(body),
    decodeResponse: (response) => decodeUser(readObject(readObject(response, "accepted invitation")["user"], "user")),
  });
}

/** Log in. The server sets the HttpOnly session cookie; the CSRF token comes back here. */
export function startSession(credentials: SignInCredentials): Promise<BrowserSession> {
  const body = {
    email: credentials.email,
    password: credentials.password,
    transport: "cookie",
  } satisfies ApiSchema<"LoginBody">;
  return requestJson({
    method: "POST",
    path: "/accounts/sessions",
    body: jsonBody(body),
    decodeResponse: (response) =>
      decodeBrowserSession(readObject(readObject(response, "started session")["session"], "session")),
  });
}

/** The session of this browser, or `null` when it has none (or it has ended). */
export async function readCurrentSession(signal?: AbortSignal): Promise<BrowserSession | null> {
  try {
    return await requestJson({
      method: "GET",
      path: "/accounts/sessions/current",
      signal,
      decodeResponse: (response) => decodeBrowserSession(readObject(response, "session")),
    });
  } catch (caught) {
    if (isProblemWithCode(toUiError(caught), "authentication_required")) {
      return null;
    }
    throw caught;
  }
}

/** Log out. A session that has ended already counts as logged out. */
export async function endCurrentSession(): Promise<void> {
  try {
    await requestWithoutContent({ method: "DELETE", path: "/accounts/sessions/current" });
  } catch (caught) {
    if (!isProblemWithCode(toUiError(caught), "authentication_required")) {
      throw caught;
    }
  }
}

// Password reset and email verification wait for Q-36; their screens stay, wired to these.

export function requestPasswordReset(_email: string): Promise<void> {
  return rejectUntilAvailable("passwordReset");
}

export function confirmPasswordReset(_token: string, _newPassword: string): Promise<void> {
  return rejectUntilAvailable("passwordReset");
}

export function confirmEmailVerification(_token: string): Promise<void> {
  return rejectUntilAvailable("emailVerification");
}

function decodeUser(user: JsonObject): SignedInAccount {
  return {
    userId: readString(user, "id"),
    email: readString(user, "email"),
    displayName: readString(user, "display_name"),
    accountRole: readOneOf(user, "account_role", ACCOUNT_ROLES),
  };
}

function decodeBrowserSession(session: JsonObject): BrowserSession {
  return {
    account: decodeUser(readObject(session["user"], "session user")),
    // `null` only for bearer sessions; a cookie session without it breaks the contract.
    csrfToken: readString(session, "csrf_token"),
    expiresAt: readString(session, "expires_at"),
  };
}
