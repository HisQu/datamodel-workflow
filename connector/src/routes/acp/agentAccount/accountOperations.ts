import type { ConnectorConfiguration } from "../../../config/loadConfiguration.js";
import type { Logger } from "../../../logging/logger.js";
import { AgentProfileError, configuredSetupOf, profileVariableOf } from "../adapterLaunch.js";
import { resolveAgentTarget, type AgentTarget } from "../agentTarget.js";
import { AccountOperationRun } from "./accountOperationRun.js";
import type { AccountOperationRequest, AccountOperationStart, RunningAccountOperation } from "./accountOperation.js";
import type { AccountPresentation, TerminalPresentation } from "./accountPresentation.js";
import { AccountScopeFolderError, beginScopeChange } from "./accountScopes.js";
import { credentialDecision, credentialPolicyOf } from "./credentialStore.js";

/** Closes this process's idle adapter sessions of a scope before its login changes; the runtime's session registry. */
export interface IdleSessions {
  closeIdle(scopeKey: string): Promise<void>;
}

export interface AccountOperationsInput {
  /** Read at each start, so a change to an agent applies at once. */
  readonly configuration: ConnectorConfiguration;
  readonly dataDirectory: string;
  readonly connectorVersion: string;
  readonly idleSessions: IdleSessions;
  readonly logger: Logger;
}

/** How long an ended operation stays known, so a repeated request gets its end instead of starting again. */
const keptAfterEndMilliseconds = 15 * 60 * 1000;
const maximumKept = 64;

/**
 * The connector's account operations (plan C1-P1): one at a time per account scope, across this
 * installation's processes; each known by its ID while it runs and for a while after. The PC's
 * page, the server's request (P2, P3) and `agents login` start them here; the runtime holds one.
 */
export class AccountOperations {
  private readonly operations = new Map<string, { readonly request: AccountOperationRequest; readonly run: AccountOperationRun }>();
  private stopping = false;

  constructor(private readonly input: AccountOperationsInput) {}

  /**
   * Starts the operation, or answers the one with that ID. `presentation` is where its challenge
   * shows; without one only logins the agent completes in a browser it opens itself are used.
   */
  start(request: AccountOperationRequest, presentation: AccountPresentation | TerminalPresentation | null): AccountOperationStart {
    const known = this.operations.get(request.operationId);
    if (known !== undefined) {
      const same = known.request.agentId === request.agentId && known.request.setup === request.setup && known.request.action === request.action;
      return same ? { kind: "running", operation: known.run } : { kind: "refused", refusal: "not_available", detail: "That operation ID names another operation." };
    }
    if (this.stopping) return { kind: "refused", refusal: "not_available", detail: "The connector is stopping." };
    const target = this.targetOf(request);
    if (target.kind === "refused") return target;
    const decision = credentialDecision(target.target.credentialStore, credentialPolicyOf(this.input.configuration));
    if (!decision.allowed) return { kind: "refused", refusal: "unsupported", detail: decision.reason };
    const sharedSignOut = target.target.setup === "extend" && request.action !== "sign_in";
    const confirmedBefore = presentation !== null && "kind" in presentation && presentation.confirmedSharedSignOut;
    if (sharedSignOut && (presentation === null || ("kind" in presentation && !confirmedBefore))) {
      return { kind: "refused", refusal: "unsupported", detail: "Signing out the person's own login needs their yes on this PC." };
    }
    let scope: ReturnType<typeof beginScopeChange>;
    try {
      scope = beginScopeChange(this.input.dataDirectory, target.target.scopeKey);
    } catch (error) {
      if (!(error instanceof AccountScopeFolderError)) throw error;
      return { kind: "refused", refusal: "not_available", detail: error.message };
    }
    if (scope.kind === "busy") {
      return { kind: "refused", refusal: "busy", detail: scope.by === "turn" ? "A DMW turn uses this agent's login now." : "Another account operation runs for this login." };
    }
    let run: AccountOperationRun;
    try {
      run = new AccountOperationRun(request, target.target, scope.change, presentation, {
        connectorVersion: this.input.connectorVersion,
        initializeTimeoutMilliseconds: this.input.configuration.limits.agent_initialize_timeout_seconds * 1000,
        confirms: sharedSignOut && !confirmedBefore,
        idleSessions: this.input.idleSessions,
      });
    } catch (error) {
      // The run owns the scope from here; one that never began gives it back.
      scope.change.release();
      throw error;
    }
    this.keep(request, run);
    this.input.logger.log("info", "account_operation_started", { agent_id: request.agentId, setup: request.setup, action: request.action });
    void run.ended.then((end) => {
      this.input.logger.log(end.state === "succeeded" ? "info" : "warn", "account_operation_ended", {
        agent_id: request.agentId, setup: request.setup, action: request.action, state: end.state, failure: end.failure,
      });
    });
    return { kind: "running", operation: run };
  }

  get(operationId: string): RunningAccountOperation | undefined {
    return this.operations.get(operationId)?.run;
  }

  /** Every operation of the agent that hasn't ended, for its page entry. */
  runningFor(agentId: string): RunningAccountOperation[] {
    return [...this.operations.values()].filter(({ request, run }) => request.agentId === agentId && !run.hasEnded).map(({ run }) => run);
  }

  /** Ends every running operation and waits until each has; the connector stops. */
  async stop(): Promise<void> {
    this.stopping = true;
    const running = [...this.operations.values()].map(({ run }) => run);
    for (const run of running) run.cancel();
    await Promise.all(running.map((run) => run.ended));
  }

  private targetOf(request: AccountOperationRequest): { readonly kind: "resolved"; readonly target: AgentTarget } | Extract<AccountOperationStart, { kind: "refused" }> {
    const agent = this.input.configuration.agents[request.agentId];
    if (agent === undefined) return { kind: "refused", refusal: "not_available", detail: `No agent ${request.agentId} is on on this PC.` };
    if (request.setup === "extend" && configuredSetupOf(agent) === "dmw_only") {
      return { kind: "refused", refusal: "unsupported", detail: "This agent runs DMW only on this PC." };
    }
    if (request.setup === "dmw_only" && profileVariableOf(agent) === undefined) {
      return { kind: "refused", refusal: "unsupported", detail: "DMW can't give this agent a folder of its own." };
    }
    let resolved: ReturnType<typeof resolveAgentTarget>;
    try {
      resolved = resolveAgentTarget(request.agentId, agent, request.setup, this.input.dataDirectory);
    } catch (error) {
      if (!(error instanceof AgentProfileError)) throw error;
      return { kind: "refused", refusal: "unsupported", detail: error.message };
    }
    if (resolved.kind === "not_installed") return { kind: "refused", refusal: "not_available", detail: resolved.reason };
    return resolved;
  }

  private keep(request: AccountOperationRequest, run: AccountOperationRun): void {
    this.operations.set(request.operationId, { request, run });
    void run.ended.then(() => {
      const forget = setTimeout(() => { this.operations.delete(request.operationId); }, keptAfterEndMilliseconds);
      forget.unref();
    });
    if (this.operations.size <= maximumKept) return;
    for (const [operationId, kept] of this.operations) {
      if (this.operations.size <= maximumKept) break;
      if (kept.run.hasEnded) this.operations.delete(operationId);
    }
  }
}
