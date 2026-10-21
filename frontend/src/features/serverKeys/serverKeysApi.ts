import { jsonBody, requestJson } from "../../api/http/httpClient";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../../api/http/jsonDecoding";

/**
 * Server keys and key-use grants (ADR-0023, built provisionally, awaiting acceptance):
 * account administrators only. A key goes in once and never comes back; only its last four
 * characters are shown. Routes: `server/src/dmw/api/routes/server_keys/__init__.py`.
 */

export const API_KINDS = ["openai", "anthropic", "gemini", "openai_compatible"] as const;
export type ApiKind = (typeof API_KINDS)[number];
export const GRANT_KINDS = ["standard", "trial", "pool"] as const;
export type GrantKind = (typeof GRANT_KINDS)[number];
const GRANT_STATES = ["active", "suspended", "revoked"] as const;
export type GrantState = (typeof GRANT_STATES)[number];
const KEY_STATES = ["active", "revoked"] as const;
export type GrantAction = "suspend" | "resume" | "revoke";

export interface ServerKey {
  readonly keyId: string;
  readonly routeId: string;
  readonly api: string;
  readonly baseUrl: string | null;
  readonly trialAllowed: boolean;
  /** The provider's terms let a Thread's host pay for its participants on this key. */
  readonly hostPaysAllowed: boolean;
  readonly models: readonly string[];
  readonly hint: string;
  readonly state: (typeof KEY_STATES)[number];
  readonly addedAt: string;
}

export interface GrantTerms {
  /** `null`: every route. */
  readonly routes: readonly string[] | null;
  readonly budgetCalls: number | null;
  readonly budgetTokens: number | null;
  /** ISO 8601; required for trials, which get a default. */
  readonly expiresAt: string | null;
}

export interface Grant extends GrantTerms {
  readonly grantId: string;
  /** `null` for the pool. */
  readonly userId: string | null;
  readonly userName: string | null;
  readonly kind: GrantKind;
  readonly state: GrantState;
  readonly usage: { readonly period: string; readonly usedCalls: number; readonly usedTokens: number };
  readonly online: boolean;
}

export interface ServerKeysOverview {
  readonly available: boolean;
  readonly offReason: string | null;
  readonly keys: readonly ServerKey[];
  readonly grants: readonly Grant[];
}

export interface NewServerKey {
  readonly routeId: string;
  readonly api: ApiKind;
  readonly baseUrl: string | null;
  readonly trialAllowed: boolean;
  readonly hostPaysAllowed: boolean;
  readonly apiKey: string;
}

export interface Account {
  readonly userId: string;
  readonly displayName: string;
  readonly email: string;
}

export function readServerKeys(signal?: AbortSignal): Promise<ServerKeysOverview> {
  return requestJson({ method: "GET", path: "/server-keys", signal, decodeResponse: decodeOverview });
}

export function addServerKey(key: NewServerKey): Promise<ServerKey> {
  return requestJson({
    method: "POST",
    path: "/server-keys/keys",
    body: jsonBody({
      route_id: key.routeId,
      api: key.api,
      base_url: key.baseUrl,
      trial_allowed: key.trialAllowed,
      host_pays_allowed: key.hostPaysAllowed,
      api_key: key.apiKey,
    }),
    decodeResponse: (body) => decodeKey(readObject(body, "server key")),
  });
}

export function changeServerKey(keyId: string, flags: { trialAllowed: boolean; hostPaysAllowed: boolean }): Promise<ServerKey> {
  return requestJson({
    method: "PUT",
    path: `/server-keys/keys/${encodeURIComponent(keyId)}`,
    body: jsonBody({ trial_allowed: flags.trialAllowed, host_pays_allowed: flags.hostPaysAllowed }),
    decodeResponse: (body) => decodeKey(readObject(body, "server key")),
  });
}

export function revokeServerKey(keyId: string): Promise<ServerKey> {
  return requestJson({
    method: "POST",
    path: `/server-keys/keys/${encodeURIComponent(keyId)}/revoke`,
    decodeResponse: (body) => decodeKey(readObject(body, "server key")),
  });
}

/** `userId` is `null` exactly for the pool. */
export function issueGrant(userId: string | null, kind: GrantKind, terms: GrantTerms): Promise<Grant> {
  return requestJson({
    method: "POST",
    path: "/server-keys/grants",
    body: jsonBody({ user_id: userId, kind, ...termsBody(terms) }),
    decodeResponse: (body) => decodeGrant(readObject(body, "grant")),
  });
}

export function changeGrant(grantId: string, terms: GrantTerms): Promise<Grant> {
  return requestJson({
    method: "PUT",
    path: `/server-keys/grants/${encodeURIComponent(grantId)}`,
    body: jsonBody(termsBody(terms)),
    decodeResponse: (body) => decodeGrant(readObject(body, "grant")),
  });
}

export function moveGrant(grantId: string, action: GrantAction): Promise<Grant> {
  return requestJson({
    method: "POST",
    path: `/server-keys/grants/${encodeURIComponent(grantId)}/${action}`,
    decodeResponse: (body) => decodeGrant(readObject(body, "grant")),
  });
}

/** Active accounts, for choosing whom to grant key use. */
export function listActiveAccounts(signal?: AbortSignal): Promise<readonly Account[]> {
  return requestJson({
    method: "GET",
    path: "/accounts/users",
    signal,
    decodeResponse: (body) =>
      readArray(body, "users", (item) => readObject(item, "user"))
        .filter((user) => readString(user, "state") === "active")
        .map((user) => ({ userId: readString(user, "id"), displayName: readString(user, "display_name"), email: readString(user, "email") })),
  });
}

function termsBody(terms: GrantTerms): Record<string, unknown> {
  return { routes: terms.routes, budget_calls: terms.budgetCalls, budget_tokens: terms.budgetTokens, expires_at: terms.expiresAt };
}

export function decodeOverview(body: unknown): ServerKeysOverview {
  const overview = readObject(body, "server keys");
  return {
    available: readBoolean(overview, "available"),
    offReason: readNullableString(overview, "off_reason"),
    keys: readArray(overview["keys"], "keys", (item) => decodeKey(readObject(item, "server key"))),
    grants: readArray(overview["grants"], "grants", (item) => decodeGrant(readObject(item, "grant"))),
  };
}

function decodeKey(key: JsonObject): ServerKey {
  return {
    keyId: readString(key, "key_id"),
    routeId: readString(key, "route_id"),
    api: readString(key, "api"),
    baseUrl: readNullableString(key, "base_url"),
    trialAllowed: readBoolean(key, "trial_allowed"),
    hostPaysAllowed: readBoolean(key, "host_pays_allowed"),
    models: readArray(key["models"], "models", (model) => String(model)),
    hint: readString(key, "hint"),
    state: readOneOf(key, "state", KEY_STATES),
    addedAt: readString(key, "added_at"),
  };
}

function decodeGrant(grant: JsonObject): Grant {
  const usage = readObject(grant["usage"], "usage");
  const routes = grant["routes"];
  return {
    grantId: readString(grant, "grant_id"),
    userId: readNullableString(grant, "user_id"),
    userName: readNullableString(grant, "user_name"),
    kind: readOneOf(grant, "kind", GRANT_KINDS),
    state: readOneOf(grant, "state", GRANT_STATES),
    routes: routes === null ? null : readArray(routes, "routes", (route) => String(route)),
    budgetCalls: readNullableInteger(grant, "budget_calls"),
    budgetTokens: readNullableInteger(grant, "budget_tokens"),
    expiresAt: readNullableString(grant, "expires_at"),
    usage: { period: readString(usage, "period"), usedCalls: readInteger(usage, "used_calls"), usedTokens: readInteger(usage, "used_tokens") },
    online: readBoolean(grant, "online"),
  };
}
