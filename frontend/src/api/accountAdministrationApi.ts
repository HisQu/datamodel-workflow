import { ACCOUNT_ROLES, ACCOUNT_STATES, type AccountRole, type AccountState } from "./accountsApi";
import { requestJson } from "./http/httpClient";
import { readArray, readBoolean, readObject, readOneOf, readString, type JsonObject } from "./http/jsonDecoding";

/**
 * Account administration (administrators, `manage_accounts`): the registrations that wait for
 * a decision, and approving or rejecting them (Q-36). Routes:
 * `server/src/dmw/api/routes/accounts/users.py`.
 */

export interface PendingAccount {
  readonly userId: string;
  readonly email: string;
  readonly displayName: string;
  readonly accountRole: AccountRole;
  /** A passwordless historical actor, rather than a sign-up. */
  readonly invited: boolean;
  /** `pending_verification`: the email is not confirmed yet; `pending_approval`: it is. */
  readonly state: AccountState;
  /** ISO 8601. */
  readonly registeredAt: string;
}

export function listPendingAccounts(signal?: AbortSignal): Promise<readonly PendingAccount[]> {
  return requestJson({
    method: "GET",
    path: "/accounts/users/pending",
    signal,
    decodeResponse: (body) => readArray(body, "pending accounts", (item) => decodeAccount(readObject(item, "user"))),
  });
}

/** Every account of the installation, in the same shape (administrators). */
export function listAccounts(signal?: AbortSignal): Promise<readonly PendingAccount[]> {
  return requestJson({
    method: "GET",
    path: "/accounts/users",
    signal,
    decodeResponse: (body) => readArray(body, "accounts", (item) => decodeAccount(readObject(item, "user"))),
  });
}

export function approveAccount(userId: string): Promise<PendingAccount> {
  return decide(userId, "approve");
}

export function rejectAccount(userId: string): Promise<PendingAccount> {
  return decide(userId, "reject");
}

function decide(userId: string, decision: "approve" | "reject"): Promise<PendingAccount> {
  return requestJson({
    method: "POST",
    path: `/accounts/users/${encodeURIComponent(userId)}/${decision}`,
    decodeResponse: (body) => decodeAccount(readObject(body, "user")),
  });
}

function decodeAccount(user: JsonObject): PendingAccount {
  return {
    userId: readString(user, "id"),
    email: readString(user, "email"),
    displayName: readString(user, "display_name"),
    accountRole: readOneOf(user, "account_role", ACCOUNT_ROLES),
    invited: readBoolean(user, "invited"),
    state: readOneOf(user, "state", ACCOUNT_STATES),
    registeredAt: readString(user, "created_at"),
  };
}
