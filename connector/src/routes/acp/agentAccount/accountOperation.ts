import type { AgentSetupKind } from "../../../protocol/messages.js";
import { StateMachine } from "../../../stateMachine/stateMachine.js";
import type { AccountChallenge } from "./accountPresentation.js";
import type { AccountLabel } from "./accountStatus.js";

/**
 * What a person asks of an agent's own account on this PC (C1-I1, C1-I3): sign it in, sign it
 * out, or change it, which is the connector's sign-out then sign-in as one operation. The
 * account is the agent's own login in one setup's configuration folder (AP-1); DMW never holds
 * its credentials.
 */
export type AccountAction = "sign_in" | "sign_out" | "change_account";

/**
 * Where an account operation is (plan C1-P1). `awaiting_person`: someone at this PC must act,
 * on the local confirmation before a shared `extend` login changes or on the provider's page or
 * code. `checking`: native steps that need nobody, the sign-out itself and the agent's own
 * status check. The four ends are final.
 */
export type AccountOperationState = "starting" | "awaiting_person" | "checking" | "succeeded" | "failed" | "cancelled" | "expired";

export type AccountOperationEnd = Extract<AccountOperationState, "succeeded" | "failed" | "cancelled" | "expired">;

/** Why no operation started. `update_needed` is the server's, for a connector too old to know the action. */
export type AccountRefusal = "busy" | "not_available" | "unsupported" | "update_needed";

/**
 * Why an operation `failed`, as the web may show it (no detail text crosses the wire):
 * `no_method`, the agent offers no login DMW can start; `login_failed`, its login ended without
 * success; `not_verified`, its own status didn't confirm the result; `still_signed_in`, it still
 * reports a login after signing out (a key from its environment, say); `agent_failed`, its
 * adapter didn't start.
 */
export type AccountFailure = "no_method" | "login_failed" | "not_verified" | "still_signed_in" | "agent_failed";

/** The longest an operation runs, every phase of `change_account` included; then it ends `expired`. */
export const accountOperationDeadlineMilliseconds = 10 * 60 * 1000;

const ends: readonly AccountOperationState[] = ["succeeded", "failed", "cancelled", "expired"];

/** `checking → awaiting_person` only between `change_account`'s sign-out and its sign-in. */
const singleMachine = new StateMachine<AccountOperationState>("account operation", {
  starting: ["awaiting_person", "checking", ...ends],
  awaiting_person: ["checking", ...ends],
  checking: [...ends],
  succeeded: [],
  failed: [],
  cancelled: [],
  expired: [],
});

const changeMachine = new StateMachine<AccountOperationState>("account change", {
  starting: ["awaiting_person", "checking", ...ends],
  awaiting_person: ["checking", ...ends],
  checking: ["awaiting_person", ...ends],
  succeeded: [],
  failed: [],
  cancelled: [],
  expired: [],
});

/** The transitions an action's operation may take. */
export function accountOperationMachine(action: AccountAction): StateMachine<AccountOperationState> {
  return action === "change_account" ? changeMachine : singleMachine;
}

export function isAccountOperationEnd(state: AccountOperationState): state is AccountOperationEnd {
  return ends.includes(state);
}

/**
 * How the person signs in where the agent offers a choice (C1-I1: "the sign in doesnt open").
 * `browser`, the default: the agent opens the provider's page in this PC's browser itself.
 * `code`: the agent gives an address and a one-time code, opened in any browser, such as Codex's
 * device code, which the person may first have to allow in ChatGPT's security settings
 * (learn.chatgpt.com/docs/auth, 7 Nov). Claude Code's login prints its address either way.
 */
export type SignInRoute = "browser" | "code";

/**
 * One request for an operation. `operationId` is the requester's (the server's UUIDv7, or the
 * PC's page's own); a repeat with the same ID starts nothing. `setup` is the one asked for:
 * `extend` for an agent configured `dedicated` is refused, never turned into `dmw_only`.
 * `signInRoute` only matters for `sign_in` and `change_account`; it stays on this PC.
 */
export interface AccountOperationRequest {
  readonly operationId: string;
  readonly agentId: string;
  readonly setup: AgentSetupKind;
  readonly action: AccountAction;
  readonly signInRoute?: SignInRoute;
}

/**
 * Where an operation is, with its failure: every `failed` names one reason, and no other state
 * has one, so neither can be built otherwise (lead, 7 Nov). `login_failed` is the reason for a
 * native step that failed in a way DMW can't name.
 */
export type AccountOperationPhase =
  | { readonly state: Exclude<AccountOperationState, "failed">; readonly failure: null }
  | { readonly state: "failed"; readonly failure: AccountFailure };

/**
 * An operation as its owner reports it. `account` is what the agent itself reported after the
 * operation, on this PC only: never logged, never sent.
 */
export type AccountOperationSnapshot = AccountOperationPhase & {
  readonly operationId: string;
  readonly agentId: string;
  readonly setup: AgentSetupKind;
  readonly action: AccountAction;
  readonly account: AccountLabel;
};

/** What asking for an operation gave: a refusal, or the operation (a new one, or the one with that ID). */
export type AccountOperationStart =
  | { readonly kind: "refused"; readonly refusal: Exclude<AccountRefusal, "update_needed">; readonly detail: string }
  | { readonly kind: "running"; readonly operation: RunningAccountOperation };

/** A running or recently ended operation, held by the connector's operation registry. */
export interface RunningAccountOperation {
  snapshot(): AccountOperationSnapshot;
  /** Each state change, in order, until the end; called at once with the current snapshot. */
  onChange(listener: (snapshot: AccountOperationSnapshot) => void): () => void;
  /** What the person must act on now, on this PC only; `null` when nothing. */
  challenge(): AccountChallenge | null;
  /** The person's yes to the confirmation it waits for; `false` when it waits for none. */
  confirm(): boolean;
  /** The code the provider's page showed, typed back; `false` when it waits for none or the code is not one. */
  enterCode(code: string): boolean;
  /** Ends it as `cancelled` if it hasn't ended; its processes end with it. */
  cancel(): void;
  /** Resolves with its end, never rejects. */
  readonly ended: Promise<AccountOperationSnapshot>;
}
