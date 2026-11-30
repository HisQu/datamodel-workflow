import type { Logger } from "../logging/logger.js";
import type { AccountChangeFailure } from "../protocol/messages.js";
import { StateMachine } from "../stateMachine/stateMachine.js";
import { readJsonFile, writeJsonFileAtomically } from "../storage/atomicJsonFile.js";

/** What the agent's own answer showed of its login. */
export type AccountLogin = "signed_in" | "needs_sign_in";

/** Where one agent's account stands (connector.md, "Agent account state"). */
export type AgentAccountState =
  | { readonly kind: "unknown" | AccountLogin | "signing_in" | "signing_out" }
  | { readonly kind: "operation_failed"; readonly cause: AccountChangeFailure };

type AccountStateKind = AgentAccountState["kind"];

const either: readonly AccountStateKind[] = ["signed_in", "needs_sign_in", "signing_in", "signing_out"];
const agentAccountMachine = new StateMachine<AccountStateKind>("agent account", {
  unknown: either,
  signed_in: either,
  needs_sign_in: either,
  operation_failed: either,
  signing_in: ["signed_in", "operation_failed", "unknown"],
  signing_out: ["needs_sign_in", "operation_failed", "unknown"],
});

/** How an operation ended: the login it reached, why it failed, or that it was ended early on purpose. */
export type AccountOperationEnd = AccountLogin | AccountChangeFailure | "cancelled";

/** One check of the agent's login, begun before its request is sent; its answer counts only if no sign-in or sign-out began or ended meanwhile. */
export interface LoginCheck {
  observe(login: AccountLogin): void;
}

const fileFormat = "dmw-account-changes/1";
const knownFailures: Readonly<Record<AccountChangeFailure, true>> = { sign_out_unsupported: true, sign_out_failed: true, sign_in_unsupported: true, sign_in_timed_out: true, sign_in_failed: true };
const isAccountChangeFailure = (value: unknown): value is AccountChangeFailure => typeof value === "string" && Object.hasOwn(knownFailures, value);

/** The login a failed operation meant to reach. */
function meantLogin(cause: AccountChangeFailure): AccountLogin {
  return cause === "sign_out_unsupported" || cause === "sign_out_failed" ? "needs_sign_in" : "signed_in";
}

/**
 * The one owner of each agent's account state (IM-CONNECTORS): the runtime's agent control
 * moves it through sign-ins and sign-outs, and checks that ask the agent itself move it by
 * what they observed. The capability report reads from it; nothing else guesses a login.
 * A failed operation stays the state, kept in `file` across restarts, until a check shows the
 * login it meant to reach or the next operation starts.
 */
export class AgentAccounts {
  private readonly states = new Map<string, AgentAccountState>();
  /** Per agent, how many times a sign-in or sign-out began or ended: a check begun in an earlier one says nothing now. */
  private readonly operationCounts = new Map<string, number>();
  private readonly listeners: (() => void)[] = [];

  /** `file` keeps failed operations across restarts; `null` keeps nothing, for a one-off report. */
  constructor(private readonly file: string | null, private readonly logger?: Logger) {
    let saved: unknown;
    try {
      saved = file === null ? undefined : readJsonFile(file);
    } catch {
      logger?.log("warn", "account_changes_unreadable");
    }
    const record = typeof saved === "object" && saved !== null ? (saved as { format?: unknown; failures?: unknown }) : null;
    if (record?.format !== fileFormat || typeof record.failures !== "object" || record.failures === null) return;
    for (const [agentId, cause] of Object.entries(record.failures)) {
      if (isAccountChangeFailure(cause)) this.states.set(agentId, { kind: "operation_failed", cause });
    }
  }

  state(agentId: string): AgentAccountState {
    return this.states.get(agentId) ?? { kind: "unknown" };
  }

  /** Why the agent's last sign-in or sign-out failed, while that is its state. */
  failure(agentId: string): AccountChangeFailure | null {
    const state = this.state(agentId);
    return state.kind === "operation_failed" ? state.cause : null;
  }

  /** Whether the report says the agent needs a sign-in: it was found signed out, is signing in, or failed to. */
  needsSignIn(agentId: string): boolean {
    const state = this.state(agentId);
    return state.kind === "needs_sign_in" || state.kind === "signing_in" || (state.kind === "operation_failed" && meantLogin(state.cause) === "signed_in");
  }

  onChange(listener: () => void): void {
    this.listeners.push(listener);
  }

  operationStarted(agentId: string, operation: "sign_in" | "sign_out"): void {
    this.countOperation(agentId);
    this.move(agentId, { kind: operation === "sign_in" ? "signing_in" : "signing_out" });
  }

  operationEnded(agentId: string, end: AccountOperationEnd): void {
    this.countOperation(agentId);
    this.move(agentId, end === "cancelled" ? { kind: "unknown" } : end === "signed_in" || end === "needs_sign_in" ? { kind: end } : { kind: "operation_failed", cause: end });
  }

  /**
   * Begins a check of the agent's login before its request is sent. Its answer is void when a
   * sign-in or sign-out began or ended meanwhile, and while one runs. A failed operation ends
   * only on the login it meant to reach; the other login is what its failure already says.
   */
  beginCheck(agentId: string): LoginCheck {
    const begunIn = this.operationCounts.get(agentId) ?? 0;
    return {
      observe: (login) => {
        const state = this.state(agentId);
        if ((this.operationCounts.get(agentId) ?? 0) !== begunIn || state.kind === "signing_in" || state.kind === "signing_out") return;
        if (state.kind === "operation_failed" && meantLogin(state.cause) !== login) return;
        this.move(agentId, { kind: login });
      },
    };
  }

  private countOperation(agentId: string): void {
    this.operationCounts.set(agentId, (this.operationCounts.get(agentId) ?? 0) + 1);
  }

  private move(agentId: string, next: AgentAccountState): void {
    const current = this.state(agentId);
    if (current.kind === next.kind && this.failure(agentId) === (next.kind === "operation_failed" ? next.cause : null)) return;
    agentAccountMachine.assertTransition(current.kind, next.kind);
    this.states.set(agentId, next);
    if (current.kind === "operation_failed" || next.kind === "operation_failed") this.save();
    for (const listener of this.listeners) listener();
  }

  /** Only failed operations are kept: every other state is observed again after a restart. */
  private save(): void {
    if (this.file === null) return;
    const failures = Object.fromEntries([...this.states].flatMap(([agentId, state]) => (state.kind === "operation_failed" ? [[agentId, state.cause]] : [])));
    try {
      writeJsonFileAtomically(this.file, { format: fileFormat, failures });
    } catch {
      this.logger?.log("warn", "account_changes_not_saved");
    }
  }
}
