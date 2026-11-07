import type { AgentTarget } from "../agentTarget.js";
import {
  accountOperationDeadlineMilliseconds,
  accountOperationMachine,
  isAccountOperationEnd,
  type AccountFailure,
  type AccountOperationPhase,
  type AccountOperationRequest,
  type AccountOperationSnapshot,
  type AccountOperationState,
  type RunningAccountOperation,
} from "./accountOperation.js";
import type { AccountChallenge, AccountPresentation, TerminalPresentation } from "./accountPresentation.js";
import type { ScopeChange } from "./accountScopes.js";
import { unknownAccount, type AccountLabel } from "./accountStatus.js";
import type { IdleSessions } from "./accountOperations.js";
import { signInTarget } from "./agentSignIn.js";
import { readAuthStatus, signOutTarget } from "./nativeAccount.js";

export interface AccountRunSettings {
  readonly connectorVersion: string;
  readonly initializeTimeoutMilliseconds: number;
  /** Whether the person confirms first: the login is their own (`extend`) and it is signed out. */
  readonly confirms: boolean;
  readonly idleSessions: IdleSessions;
}

/** A code typed back from the provider's page: printable, no spaces, bounded. */
const enteredCodePattern = /^[\x21-\x7e]{1,512}$/;

/**
 * One account operation from its start to its end (design note I-1 to I-4): it holds the scope
 * it was given for its whole life, closes the scope's idle sessions before the login changes,
 * bumps the scope's generation once a native step ran, and ends within its deadline with every
 * process it started. Its challenge is shown only through its presentation.
 */
export class AccountOperationRun implements RunningAccountOperation {
  readonly ended: Promise<AccountOperationSnapshot>;
  private phase: AccountOperationPhase = { state: "starting", failure: null };
  private account: AccountLabel = unknownAccount;
  private shown: AccountChallenge | null = null;
  private readonly listeners = new Set<(snapshot: AccountOperationSnapshot) => void>();
  private readonly abort = new AbortController();
  private ending: "cancelled" | "expired" | null = null;
  private confirmed: (() => void) | null = null;
  private codeSink: ((code: string) => void) | null = null;
  private readonly startedAt = Date.now();

  constructor(
    private readonly request: AccountOperationRequest,
    private readonly target: AgentTarget,
    private readonly change: ScopeChange,
    private readonly presentation: AccountPresentation | TerminalPresentation | null,
    private readonly settings: AccountRunSettings,
  ) {
    const deadline = setTimeout(() => { this.giveUp("expired"); }, accountOperationDeadlineMilliseconds);
    deadline.unref();
    this.ended = this.run()
      .catch((): AccountOperationPhase => ({ state: "failed", failure: "login_failed" }))
      .then((phase) => {
        this.settle(phase);
        return this.snapshot();
      })
      .finally(() => {
        clearTimeout(deadline);
        this.change.release();
      });
  }

  get hasEnded(): boolean {
    return isAccountOperationEnd(this.phase.state);
  }

  snapshot(): AccountOperationSnapshot {
    return { ...this.phase, operationId: this.request.operationId, agentId: this.request.agentId, setup: this.request.setup, action: this.request.action, account: this.account };
  }

  onChange(listener: (snapshot: AccountOperationSnapshot) => void): () => void {
    this.listeners.add(listener);
    listener(this.snapshot());
    return () => { this.listeners.delete(listener); };
  }

  challenge(): AccountChallenge | null {
    return this.shown;
  }

  confirm(): boolean {
    const confirmed = this.confirmed;
    if (confirmed === null) return false;
    this.confirmed = null;
    confirmed();
    return true;
  }

  enterCode(code: string): boolean {
    const sink = this.codeSink;
    if (sink === null || !enteredCodePattern.test(code)) return false;
    sink(code);
    return true;
  }

  cancel(): void {
    this.giveUp("cancelled");
  }

  private giveUp(reason: "cancelled" | "expired"): void {
    if (this.hasEnded || this.ending !== null) return;
    this.ending = reason;
    this.abort.abort();
    this.confirmed?.();
  }

  private async run(): Promise<AccountOperationPhase> {
    const { action } = this.request;
    if (this.settings.confirms) {
      this.move("awaiting_person");
      this.show({ kind: "confirm", effect: "signs_out_shared_login" });
      await new Promise<void>((resolve) => { this.confirmed = resolve; });
      this.confirmed = null;
      this.show(null);
      if (this.isGivenUp()) return this.givenUp();
    }
    await this.settings.idleSessions.closeIdle(this.target.scopeKey);
    let nativeStepRan = false;
    try {
      if (action !== "sign_in") {
        this.move("checking");
        nativeStepRan = true;
        const signedOut = await signOutTarget(this.target, this.steps());
        if (this.isGivenUp()) return this.givenUp();
        if (signedOut.kind !== "signed_out") return failed(signedOut.kind === "no_method" ? "no_method" : signedOut.kind === "agent_failed" ? "agent_failed" : "login_failed");
        const status = await readAuthStatus(this.target, this.steps());
        if (this.isGivenUp()) return this.givenUp();
        if (status.kind !== "reported") return failed("not_verified");
        if (status.report.kind === "signed_in") return failed("still_signed_in");
        if (action === "sign_out") return { state: "succeeded", failure: null };
        this.move("awaiting_person");
      } else {
        this.move("awaiting_person");
      }
      nativeStepRan = true;
      const signedIn = await signInTarget(this.target, {
        ...this.steps(),
        loginTimeoutMilliseconds: Math.max(0, this.startedAt + accountOperationDeadlineMilliseconds - Date.now()),
        presentation: this.presentation === null ? null
          : "kind" in this.presentation ? "terminal"
          : { show: (challenge) => { this.show(challenge); }, onCode: (sink) => { this.codeSink = sink; } },
      });
      this.codeSink = null;
      this.show(null);
      if (this.isGivenUp()) return this.givenUp();
      if (signedIn.kind !== "finished") return failed(signedIn.kind === "no_method" ? "no_method" : signedIn.kind === "agent_failed" ? "agent_failed" : "login_failed");
      this.move("checking");
      const status = await readAuthStatus(this.target, this.steps());
      if (this.isGivenUp()) return this.givenUp();
      if (status.kind !== "reported" || status.report.kind !== "signed_in") return failed("not_verified");
      this.account = status.report.account;
      return { state: "succeeded", failure: null };
    } finally {
      // Whatever came of it, the login may have changed: no session opened before runs another turn.
      if (nativeStepRan) this.change.changed();
    }
  }

  private steps(): { readonly connectorVersion: string; readonly initializeTimeoutMilliseconds: number; readonly signal: AbortSignal } {
    return { connectorVersion: this.settings.connectorVersion, initializeTimeoutMilliseconds: this.settings.initializeTimeoutMilliseconds, signal: this.abort.signal };
  }

  /** Read through a call, so an earlier check does not narrow it: a cancel or the deadline lands between awaits. */
  private isGivenUp(): boolean {
    return this.ending !== null;
  }

  private givenUp(): AccountOperationPhase {
    return { state: this.ending ?? "cancelled", failure: null };
  }

  private move(state: Exclude<AccountOperationState, "failed">): void {
    if (this.phase.state === state) return;
    accountOperationMachine(this.request.action).assertTransition(this.phase.state, state);
    this.phase = { state, failure: null };
    this.tell();
  }

  /** The end: a run that was given up meanwhile ends as given up, unless it had already succeeded. */
  private settle(phase: AccountOperationPhase): void {
    const end: AccountOperationPhase = this.ending !== null && phase.state !== "succeeded" ? { state: this.ending, failure: null } : phase;
    this.show(null);
    accountOperationMachine(this.request.action).assertTransition(this.phase.state, end.state);
    this.phase = end;
    this.tell();
    this.listeners.clear();
  }

  private show(challenge: AccountChallenge | null): void {
    if (this.shown === challenge) return;
    this.shown = challenge;
    if (this.presentation !== null && !("kind" in this.presentation)) this.presentation.show(challenge);
  }

  private tell(): void {
    const snapshot = this.snapshot();
    for (const listener of this.listeners) listener(snapshot);
  }
}

function failed(failure: AccountFailure): AccountOperationPhase {
  return { state: "failed", failure };
}
