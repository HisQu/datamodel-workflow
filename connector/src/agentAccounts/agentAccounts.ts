import type { AgentConfiguration } from "../config/generated/connectorConfiguration.js";
import type { Logger } from "../logging/logger.js";
import type { AccountChangeFailure, AgentSetupKind } from "../protocol/messages.js";
import type { AcpCall } from "../routes/acp/acpSessionOpener.js";
import { effectiveAgentSetup } from "../routes/acp/adapterLaunch.js";
import { StateMachine } from "../stateMachine/stateMachine.js";
import { readJsonFile, writeJsonFileAtomically } from "../storage/atomicJsonFile.js";

/**
 * Which login of an agent: the person's own, in their profile folder (`extend`), or DMW's own, in the
 * connector's folder (`dmw_only`, agent-profiles.md AP-1). An agent on the person's profile has both.
 */
export type AgentLogin = "own" | "dmw";

/** What the agent's own answer showed of its login. */
export type AccountLogin = "signed_in" | "needs_sign_in";

export type AccountOperation = "sign_in" | "sign_out";

/** How an operation ended: the login it reached, why it failed, or that it was ended early on purpose. */
export type AccountOperationEnd = AccountLogin | AccountChangeFailure | "cancelled";

/** A sign-in or sign-out while it runs: how to end it early, and when it has ended. */
export interface RunningOperation {
  readonly cancel: AbortController;
  readonly ended: Promise<AccountOperationEnd>;
}

/** Where one login of an agent stands (connector.md TA-5b). */
export type AgentAccountState =
  | { readonly kind: "unknown" | AccountLogin | "closed" }
  | { readonly kind: "signing_in" | "signing_out"; readonly operation: RunningOperation }
  | { readonly kind: "operation_failed"; readonly cause: AccountChangeFailure };

type AccountStateKind = AgentAccountState["kind"];

const fromSettled: readonly AccountStateKind[] = ["signed_in", "needs_sign_in", "signing_in", "signing_out", "closed"];
const agentAccountMachine = new StateMachine<AccountStateKind>("agent account", {
  unknown: fromSettled,
  signed_in: fromSettled,
  needs_sign_in: fromSettled,
  operation_failed: fromSettled,
  signing_in: ["signed_in", "operation_failed", "unknown", "closed"],
  // Change account: the sign-in follows the sign-out in one move, so nothing else can start between them.
  signing_out: ["needs_sign_in", "operation_failed", "unknown", "signing_in", "closed"],
  closed: [],
});

/** Whether a sign-in or sign-out of this login runs. */
export function isOperating(state: AgentAccountState): state is Extract<AgentAccountState, { kind: "signing_in" | "signing_out" }> {
  return state.kind === "signing_in" || state.kind === "signing_out";
}

/** One step of an operation: the agent's own sign-in or sign-out, which never rejects for a refusal of the agent's. */
export interface AccountOperationStep {
  readonly operation: AccountOperation;
  run(signal: AbortSignal): Promise<AccountOperationEnd>;
}

export type AccountOperationStart =
  | { readonly kind: "started"; readonly ended: Promise<AccountOperationEnd> }
  | { readonly kind: "busy" | "not_available" };

/**
 * The raw outcome of one ACP call, as the probe or a turn saw it: answered, ended at a Stop,
 * refused with ACP `auth_required`, or failed otherwise. `authStatus` is what the agent itself
 * reported of its login after the call (`_meta.authStatus`), where it announces one. Words in an
 * error message are no evidence: they stay in the turn's diagnostic.
 */
export interface AccountEvidence {
  /** `authenticate` and `logout` are the operations' own ends, not checks. */
  readonly call: AcpCall;
  readonly outcome: "answered" | "cancelled" | "auth_required" | "failed";
  readonly authStatus?: "signed_in" | "none" | null;
}

/** One check of the agent's login, begun before its call is made. */
export interface LoginCheck {
  observe(evidence: AccountEvidence): void;
}

const noCheck: LoginCheck = { observe: () => undefined };

/**
 * The one rule for what a call proves of a login (connector.md TA-5b): `initialize` nothing,
 * even refused; a refusal with `auth_required`, or the agent's own `none`, a signed-out agent; a
 * prompt it answered a signed-in one; a session that opens only what the agent itself reports.
 */
function loginShownBy(evidence: AccountEvidence): AccountLogin | null {
  if (evidence.call === "initialize" || evidence.outcome === "failed" || evidence.outcome === "cancelled") return null;
  if (evidence.outcome === "auth_required" || evidence.authStatus === "none") return "needs_sign_in";
  return evidence.call === "session/prompt" || evidence.authStatus === "signed_in" ? "signed_in" : null;
}

/** The login a failed operation meant to reach. */
function meantLogin(cause: AccountChangeFailure): AccountLogin {
  return cause === "sign_out_unsupported" || cause === "sign_out_failed" ? "needs_sign_in" : "signed_in";
}

/** The login an operation reaches when it succeeds. */
function reachedBy(operation: AccountOperation): AccountLogin {
  return operation === "sign_in" ? "signed_in" : "needs_sign_in";
}

const operatingKind = { sign_in: "signing_in", sign_out: "signing_out" } as const;
const failedEnd = { sign_in: "sign_in_failed", sign_out: "sign_out_failed" } as const;

/** Per login; 0.1.14's and 0.1.15's `/1`, one per agent, is not read: its logins are checked again. */
const fileFormat = "dmw-account-changes/2";
const knownFailures: Readonly<Record<AccountChangeFailure, true>> = { sign_out_unsupported: true, sign_out_failed: true, sign_in_unsupported: true, sign_in_timed_out: true, sign_in_failed: true };
const isAccountChangeFailure = (value: unknown): value is AccountChangeFailure => typeof value === "string" && Object.hasOwn(knownFailures, value);
const isAgentLogin = (value: string): value is AgentLogin => value === "own" || value === "dmw";

/** One login's state and its checks: a check counts only if it began after the last one that counted. */
interface Account {
  readonly agentId: string;
  readonly login: AgentLogin;
  state: AgentAccountState;
  checksBegun: number;
  checksCounted: number;
}

/**
 * The one owner of each agent login's account state (IM-CONNECTORS, connector.md TA-5b): it runs
 * every sign-in and sign-out, so one login has at most one at a time, and checks that ask the agent
 * itself move it by what they observed. The capability report and the PC's page read from it;
 * nothing else guesses a login. A failed operation stays the state, kept in `file` across
 * restarts, until a check shows the login it meant to reach or the next operation starts.
 * Sign-in and sign-out act on the agent's default login, the one its probe uses and the report
 * shows; a turn's check moves the login its setup runs with.
 */
export class AgentAccounts {
  private readonly accounts = new Map<string, Account>();
  private readonly listeners: (() => void)[] = [];
  /** The connector stops: every login, also one not seen yet, is closed. */
  private closed = false;

  /**
   * `agents` is the running configuration's, read at use. `file` keeps failed operations across
   * restarts; `null` keeps nothing, for a one-off report.
   */
  constructor(
    private readonly agents: Readonly<Record<string, AgentConfiguration | undefined>>,
    private readonly file: string | null,
    private readonly logger?: Logger,
  ) {
    let saved: unknown;
    try {
      saved = file === null ? undefined : readJsonFile(file);
    } catch {
      logger?.log("warn", "account_changes_unreadable");
    }
    const record = typeof saved === "object" && saved !== null ? (saved as { format?: unknown; failures?: unknown }) : null;
    if (record?.format !== fileFormat || typeof record.failures !== "object" || record.failures === null) return;
    for (const [agentId, kept] of Object.entries(record.failures)) {
      if (typeof kept !== "object" || kept === null) continue;
      for (const [login, cause] of Object.entries(kept as Record<string, unknown>)) {
        if (isAgentLogin(login) && isAccountChangeFailure(cause)) this.account(agentId, login).state = { kind: "operation_failed", cause };
      }
    }
  }

  get isClosed(): boolean {
    return this.closed;
  }

  /** The state of the login a session with this effective `setup` uses; by default the agent's default login. */
  state(agentId: string, setup?: AgentSetupKind): AgentAccountState {
    const login = this.loginOf(agentId, setup);
    if (login === null) return { kind: this.closed ? "closed" : "unknown" };
    return this.accounts.get(accountKey(agentId, login))?.state ?? { kind: this.closed ? "closed" : "unknown" };
  }

  /** Why the agent's last sign-in or sign-out failed, while that is its state. */
  failure(agentId: string): AccountChangeFailure | null {
    const state = this.state(agentId);
    return state.kind === "operation_failed" ? state.cause : null;
  }

  /**
   * Whether the report says the login a session with this effective `setup` uses (by default the agent's default
   * login) needs a sign-in: it was found signed out, is signing in, or failed to.
   */
  needsSignIn(agentId: string, setup?: AgentSetupKind): boolean {
    const state = this.state(agentId, setup);
    return state.kind === "needs_sign_in" || state.kind === "signing_in" || (state.kind === "operation_failed" && meantLogin(state.cause) === "signed_in");
  }

  onChange(listener: () => void): void {
    this.listeners.push(listener);
  }

  /**
   * Starts a sign-in or sign-out of the agent's default login, `then` after it once it reached its
   * login (change account: the sign-in after the sign-out). `busy` while one runs.
   */
  start(agentId: string, first: AccountOperationStep, then?: AccountOperationStep): AccountOperationStart {
    const login = this.loginOf(agentId);
    if (this.closed || login === null) return { kind: "not_available" };
    const account = this.account(agentId, login);
    if (isOperating(account.state)) return { kind: "busy" };
    const cancel = new AbortController();
    const operation: { cancel: AbortController; ended: Promise<AccountOperationEnd> } = { cancel, ended: Promise.resolve("cancelled") };
    this.move(account, { kind: operatingKind[first.operation], operation });
    operation.ended = this.carryOut(account, operation, then === undefined ? [first] : [first, then]);
    return { kind: "started", ended: operation.ended };
  }

  /** Ends the agent's running sign-in or sign-out early, as when it is turned off, on either login. */
  cancel(agentId: string): void {
    for (const account of this.accounts.values()) {
      if (account.agentId === agentId && isOperating(account.state)) account.state.operation.cancel.abort();
    }
  }

  /** The connector stops: every login closes, each running operation ends, and this waits until they have. */
  async close(): Promise<void> {
    this.closed = true;
    const running = [...this.accounts.values()].flatMap((account) => (isOperating(account.state) ? [account.state.operation] : []));
    for (const account of this.accounts.values()) this.move(account, { kind: "closed" });
    for (const operation of running) operation.cancel.abort();
    await Promise.all(running.map((operation) => operation.ended));
  }

  /**
   * Begins a check of the login a session with this effective `setup` uses (by default the agent's
   * default login), before its call is made.
   * Its evidence is void when a later check's counted already, when a sign-in or sign-out began or
   * ended meanwhile, and while one runs. A failed operation ends only on the login it meant to
   * reach; the other login is what its failure already says.
   */
  beginCheck(agentId: string, setup?: AgentSetupKind): LoginCheck {
    const login = this.loginOf(agentId, setup);
    if (login === null || this.closed) return noCheck;
    const account = this.account(agentId, login);
    account.checksBegun += 1;
    const order = account.checksBegun;
    return {
      observe: (evidence) => {
        const shown = loginShownBy(evidence);
        const { state } = account;
        if (shown === null || order <= account.checksCounted || isOperating(state) || state.kind === "closed") return;
        account.checksCounted = order;
        if (state.kind === "operation_failed" && meantLogin(state.cause) !== shown) return;
        this.move(account, { kind: shown });
      },
    };
  }

  /** Runs the steps in order; a step runs only after the one before reached its login. */
  private async carryOut(account: Account, operation: RunningOperation, steps: readonly AccountOperationStep[]): Promise<AccountOperationEnd> {
    for (const [index, step] of steps.entries()) {
      if (index > 0) this.move(account, { kind: operatingKind[step.operation], operation });
      // A step that throws at once or rejects, its own log included, ends as failed; settling logs nothing, so no login
      // stays busy (M5 review r1 and fix check). The step logs why itself.
      const end = await new Promise<AccountOperationEnd>((resolve) => { resolve(step.run(operation.cancel.signal)); }).catch((): AccountOperationEnd => failedEnd[step.operation]);
      // Closed meanwhile: the connector stops, and the state says so already.
      if (account.state.kind === "closed") return "cancelled";
      const settled: AccountOperationEnd = operation.cancel.signal.aborted ? "cancelled" : end;
      if (settled === reachedBy(step.operation) && index + 1 < steps.length) continue;
      this.move(account, settled === "cancelled" ? { kind: "unknown" } : settled === "signed_in" || settled === "needs_sign_in" ? { kind: settled } : { kind: "operation_failed", cause: settled });
      return settled;
    }
    return "cancelled";
  }

  /** A session's effective setup names its login as it opened; without one, the agent's default login, as configured now. */
  private loginOf(agentId: string, setup?: AgentSetupKind): AgentLogin | null {
    const agent = this.agents[agentId];
    if (agent === undefined) return null;
    return (setup ?? effectiveAgentSetup(agent)) === "extend" ? "own" : "dmw";
  }

  private account(agentId: string, login: AgentLogin): Account {
    const key = accountKey(agentId, login);
    const known = this.accounts.get(key);
    if (known !== undefined) return known;
    const fresh: Account = { agentId, login, state: { kind: this.closed ? "closed" : "unknown" }, checksBegun: 0, checksCounted: 0 };
    this.accounts.set(key, fresh);
    return fresh;
  }

  /** Every move of an operation voids the checks begun before it; closing tells nobody and keeps the kept failures. */
  private move(account: Account, next: AgentAccountState): void {
    const current = account.state;
    if (current.kind === next.kind && !isOperating(next) && failureOf(current) === failureOf(next)) return;
    agentAccountMachine.assertTransition(current.kind, next.kind);
    account.state = next;
    if (next.kind === "closed") return;
    if (isOperating(current) || isOperating(next)) account.checksCounted = account.checksBegun;
    if (current.kind === "operation_failed" || next.kind === "operation_failed") this.save();
    for (const listener of this.listeners) listener();
  }

  /** Only failed operations are kept: every other state is observed again after a restart. */
  private save(): void {
    if (this.file === null) return;
    const failures: Record<string, Partial<Record<AgentLogin, AccountChangeFailure>>> = {};
    for (const { agentId, login, state } of this.accounts.values()) {
      if (state.kind === "operation_failed") failures[agentId] = { ...failures[agentId], [login]: state.cause };
    }
    try {
      writeJsonFileAtomically(this.file, { format: fileFormat, failures });
    } catch {
      this.logger?.log("warn", "account_changes_not_saved");
    }
  }
}

function accountKey(agentId: string, login: AgentLogin): string {
  return `${login} ${agentId}`;
}

function failureOf(state: AgentAccountState): AccountChangeFailure | null {
  return state.kind === "operation_failed" ? state.cause : null;
}
