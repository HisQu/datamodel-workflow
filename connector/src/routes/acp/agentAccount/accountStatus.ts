import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";
import type { AgentSetupKind } from "../../../protocol/messages.js";

/**
 * The account the agent itself reports, on this PC only (C1-I1): the e-mail address,
 * organisation and plan its own status names, each bounded and without control characters, or
 * `unknown` when it names none. DMW never reads tokens or decodes them for a label; the label
 * is never logged and never sent to the server.
 */
export type AccountLabel =
  | { readonly kind: "unknown" }
  | { readonly kind: "reported"; readonly email: string | null; readonly organization: string | null; readonly plan: string | null };

export const unknownAccount: AccountLabel = { kind: "unknown" };

/**
 * The agent's own login report: the `authStatus` extension both carried adapters announce in
 * `initialize` (`agentCapabilities._meta.authStatus`) and push as `_auth/status_update`, from
 * their program's own status (`claude auth status --json`, Codex's account read) in the
 * environment the adapter runs in. `signed_out` is the agent's `kind: "none"`.
 */
export type AuthStatusReport =
  | { readonly kind: "signed_out" }
  | { readonly kind: "signed_in"; readonly method: SignedInMethod; readonly account: AccountLabel };

/** How the agent is signed in, by its own `kind`: its provider account, a key, a gateway or another provider's credentials. */
export type SignedInMethod = "account" | "api_key" | "gateway" | "external" | "other";

/**
 * Whether an agent is signed in in a setup, as its own status says, read once with a deadline
 * (P3's page, P9's one-time profile migration). `unknown` claims nothing either way: `not_installed`,
 * the agent's program is missing; `unsupported`, it can't run that setup (`dmw_only` without a
 * profile variable); `agent_failed`, its adapter didn't start; `no_report`, it reports no login, or
 * none before the deadline; `busy`, asked to hold the login, an account operation or a DMW turn
 * held it.
 */
export type AccountStatusAnswer =
  | { readonly kind: "signed_in"; readonly method: SignedInMethod; readonly account: AccountLabel }
  | { readonly kind: "signed_out" }
  | { readonly kind: "unknown"; readonly reason: "not_installed" | "unsupported" | "agent_failed" | "no_report" | "busy" };

/** One status read: the agent as configured (or built in) and the setup that runs. Never changes the login. */
export interface AccountStatusRequest {
  readonly agentId: string;
  readonly agent: AgentConfiguration;
  readonly setup: AgentSetupKind;
  readonly dataDirectory: string;
  readonly connectorVersion: string;
  readonly initializeTimeoutMilliseconds: number;
  /** The whole read ends by then, its adapter with it; at most 60 s. */
  readonly deadlineMilliseconds: number;
  /**
   * Hold the login for the read, as an account operation does, so that no operation is half done
   * while it is read (P9: a `change_account` between its sign-out and its sign-in would read as
   * signed out). Off, a read takes no lock and never refuses a turn.
   */
  readonly holdLogin?: true;
  /** The caller gives up early (a stopping connector): the read ends at once, its adapter with it, and claims nothing. */
  readonly signal?: AbortSignal;
}

export type ReadAccountStatus = (request: AccountStatusRequest) => Promise<AccountStatusAnswer>;

const maximumLabelLength = 200;

/** The report in an `_auth/status_update`'s params; `null` for anything else, which claims nothing. */
export function authStatusReportOf(params: unknown): AuthStatusReport | null {
  const status = field(params, "authStatus");
  const kind = field(status, "kind");
  if (typeof kind !== "string" || kind === "") return null;
  if (kind === "none") return { kind: "signed_out" };
  const account = field(status, "account");
  const email = labelOf(field(account, "email"));
  const organization = labelOf(field(account, "organization"));
  // The plan as the agent presents it ("Claude Max", "ChatGPT Plus"), only for a provider account.
  const plan = kind === "account" ? labelOf(field(status, "label")) : null;
  return {
    kind: "signed_in",
    method: kind === "account" || kind === "api_key" || kind === "gateway" || kind === "external" ? kind : "other",
    account: email === null && organization === null && plan === null ? unknownAccount : { kind: "reported", email, organization, plan },
  };
}

function field(value: unknown, name: string): unknown {
  return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>)[name] : undefined;
}

function labelOf(value: unknown): string | null {
  if (typeof value !== "string") return null;
  // eslint-disable-next-line no-control-regex -- control characters are what is removed
  const text = value.replace(/[\u0000-\u001f\u007f-\u009f]/g, "").trim();
  return text === "" ? null : text.slice(0, maximumLabelLength);
}
