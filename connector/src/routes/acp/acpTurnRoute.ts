import type { PromptResponse, RequestPermissionRequest, RequestPermissionResponse } from "@agentclientprotocol/sdk";

import type { AgentObservations } from "../../capabilities/agentObservations.js";
import type { JournaledAgentSession } from "../../journal/turnJournal.js";
import type { TurnWindow } from "./contextWindows.js";
import { defaultPermissionProfile } from "../../config/builtInProfiles.js";
import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
import type { Logger } from "../../logging/logger.js";
import type { AgentRoute, UsageRecord } from "../../protocol/messages.js";
import { createProblem, type ProblemDetails } from "../../protocol/problems.js";
import { WorkingFolderInUseError } from "../../workspaces/workingFolders.js";
import { stopReasonOf, type TurnExecution, type TurnRoute } from "../turnRoute.js";
import { answerFor, decidePermission, isMcpToolApproval, type PermissionContext } from "./permissionAnswers.js";
import {
  currentModelIdOf,
  isAuthenticationRequired,
  modeConfigOption,
  modelConfigOption,
  openAcpSession,
  PersonalSetupRefusedError,
  selectOptionsOf,
  SessionNotReopenedError,
  thoughtLevelConfigOption,
  type AcpSessionOpenerDependencies,
} from "./acpSessionOpener.js";
import type { AcpLiveSession, AcpSessionRegistry } from "./acpSessionRegistry.js";
import { effectiveAgentSetup } from "./adapterLaunch.js";
import { AccountScopeFolderError, enterScopeTurn } from "./agentAccount/accountScopes.js";
import { resolveAgentTarget, type AgentTarget } from "./agentTarget.js";
import { describeAgentFailure } from "./agentFailure.js";
import { personalSetupRefusalDetail } from "./personalLayer/personalLayerInspector.js";
import { applySessionUpdate, costDifference, newUpdateMappingState, toolCallObservation } from "./sessionUpdateMapping.js";

export interface AcpTurnRouteDependencies extends AcpSessionOpenerDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly registry: AcpSessionRegistry;
  /** Where each session key's conversation lives, for `resume` turns (the turn journal, E-2). */
  readonly agentSessions: { agentSessionOf(sessionKey: string): JournaledAgentSession | undefined };
  readonly agentObservations: AgentObservations;
  readonly logger: Logger;
}

type SessionPreparation = { readonly kind: "ready"; readonly session: AcpLiveSession } | { readonly kind: "concluded" };

/** Runs a turn through an agent the user is logged into (connector.md CN-5, CN-8, CN-11). */
export class AcpTurnRoute implements TurnRoute {
  constructor(private readonly dependencies: AcpTurnRouteDependencies) {}

  async run(execution: TurnExecution): Promise<void> {
    const route = execution.turn.route as AgentRoute;
    const scoped = this.scopeOf(execution, route);
    if (scoped === null) return;
    // A turn holds its agent's login for as long as it runs: no account operation changes it meanwhile (C1-P1).
    let entered: ReturnType<typeof enterScopeTurn>;
    try {
      entered = enterScopeTurn(this.dependencies.dataDirectory, scoped.scopeKey);
    } catch (error) {
      if (!(error instanceof AccountScopeFolderError)) throw error;
      this.fail(execution, "agent_failed", "DMW's folder for the agent's login is a link; it is not used.");
      execution.result.raiseProviderContact("none");
      return;
    }
    if (entered.kind === "busy") {
      this.fail(execution, "agent_unavailable", "The agent's login is being changed on this PC.");
      execution.result.raiseProviderContact("none");
      return;
    }
    try {
      const prepared = await this.prepareSession(execution, route, scoped, entered.turn.generation);
      if (prepared.kind === "concluded") return;
      const { session } = prepared;
      execution.events.agentSessionOpened(session.acpSessionId);
      this.dependencies.registry.startTurn(session);
      try {
        if (!(await this.selectModelAndMode(execution, session, route))) return;
        await this.prompt(execution, session);
      } finally {
        session.connection.detachSessionHandlers(session.acpSessionId);
        this.dependencies.registry.endTurn(session);
        const mode = execution.turn.agent_session.mode;
        if (mode === "isolated" || mode === "resume") await this.dependencies.registry.close(session.key);
      }
    } finally {
      entered.turn.leave();
    }
  }

  /**
   * The login the turn runs on: a `continue` turn's is its live session's; a new session's is its
   * agent target's, in the setup the turn runs with. `null` once the turn has concluded.
   */
  private scopeOf(execution: TurnExecution, route: AgentRoute): { readonly scopeKey: string; readonly target: AgentTarget | null } | null {
    const { turn } = execution;
    if (turn.agent_session.mode === "continue") {
      const existing = this.dependencies.registry.get(turn.agent_session.key);
      if (existing !== undefined) return { scopeKey: existing.accountScope.key, target: null };
      this.fail(execution, "agent_session_unavailable", "The agent session ended before the turn started.");
      return null;
    }
    const agent = this.dependencies.configuration.agents[route.agent_id];
    if (agent === undefined) throw new Error("Turn admission let through a turn without its agent.");
    let resolved: ReturnType<typeof resolveAgentTarget>;
    try {
      resolved = resolveAgentTarget(route.agent_id, agent, effectiveAgentSetup(agent, turn.agent_setup), this.dependencies.dataDirectory);
    } catch {
      this.dependencies.logger.log("warn", "acp_session_open_failed", { turn_id: turn.turn_id, agent_id: route.agent_id });
      this.fail(execution, "agent_failed", "The agent could not open a session.");
      execution.result.raiseProviderContact("none");
      return null;
    }
    if (resolved.kind === "not_installed") {
      this.dependencies.agentObservations.observeStatus(route.agent_id, "not_installed", resolved.reason);
      this.fail(execution, "agent_unavailable", "The agent adapter is not installed.");
      execution.result.raiseProviderContact("none");
      return null;
    }
    return { scopeKey: resolved.target.scopeKey, target: resolved.target };
  }

  private async prepareSession(execution: TurnExecution, route: AgentRoute, scoped: { readonly target: AgentTarget | null }, generation: number): Promise<SessionPreparation> {
    const { turn, result } = execution;
    const existing = this.dependencies.registry.get(turn.agent_session.key);
    if (turn.agent_session.mode === "continue" || scoped.target === null) {
      if (existing === undefined) {
        this.fail(execution, "agent_session_unavailable", "The agent session ended before the turn started.");
        return { kind: "concluded" };
      }
      if (existing.accountScope.generation === generation) return { kind: "ready", session: existing };
      // Its login changed since it opened, here or in another connector process: it isn't continued (C1-P1).
      await this.dependencies.registry.discardLost(existing.key);
      this.fail(execution, "agent_session_unavailable", "The agent's login changed since this session began.");
      result.raiseProviderContact("none");
      return { kind: "concluded" };
    }
    const reopen = turn.agent_session.mode === "resume" ? this.journaledSession(turn.agent_session.resumes, route.agent_id) : null;
    if (reopen === undefined) {
      this.fail(execution, "agent_session_unavailable", "This PC has no session of this agent to resume.");
      result.raiseProviderContact("none");
      return { kind: "concluded" };
    }
    try {
      const session = await openAcpSession(turn, scoped.target, { key: scoped.target.scopeKey, generation }, this.dependencies, reopen);
      this.dependencies.registry.add(session);
      return { kind: "ready", session };
    } catch (error) {
      if (isAuthenticationRequired(error)) {
        this.dependencies.agentObservations.observeStatus(route.agent_id, "not_logged_in", "The agent asks for a login.");
        this.fail(execution, "agent_unavailable", "The agent is not logged in.");
      } else if (error instanceof PersonalSetupRefusedError) {
        // What it would have run with, so the person sees the setup and, for their own one, can try DMW only.
        result.setAgentSetup(error.agentSetup);
        const { refusal } = error;
        this.fail(execution, "configuration_invalid", personalSetupRefusalDetail(refusal), {
          refusal: refusal.kind,
          ...("servers" in refusal ? { servers: [...refusal.servers] } : {}),
          ...("file" in refusal && refusal.file !== null ? { file: refusal.file } : {}),
        });
      } else if (error instanceof WorkingFolderInUseError || error instanceof SessionNotReopenedError) {
        this.fail(execution, "agent_session_unavailable", error.message);
      } else {
        this.dependencies.logger.log("warn", "acp_session_open_failed", { turn_id: turn.turn_id, agent_id: route.agent_id });
        this.fail(execution, "agent_failed", "The agent could not open a session.");
      }
      result.raiseProviderContact("none");
      return { kind: "concluded" };
    }
  }

  /** The agent's own ID of the session a `resume` turn continues; `undefined` when this PC never ran it with this agent. */
  private journaledSession(sessionKey: string | null | undefined, agentId: string): string | undefined {
    const journaled = sessionKey === null || sessionKey === undefined ? undefined : this.dependencies.agentSessions.agentSessionOf(sessionKey);
    return journaled?.agentId === agentId ? journaled.agentSessionId : undefined;
  }

  /** CN-5 step 4: select the requested model, effort and the PC owner's permission mode (TA-3), before any prompt. */
  private async selectModelAndMode(execution: TurnExecution, session: AcpLiveSession, route: AgentRoute): Promise<boolean> {
    const { connection, acpSessionId } = session;
    if (execution.turn.agent_session.mode !== "continue") this.dependencies.agentObservations.observeSession(session.agentId, session.configOptions);
    const modelOption = modelConfigOption(session.configOptions);
    if (route.model_id !== null) {
      const offered = modelOption !== undefined && selectOptionsOf(modelOption).some((choice) => choice.value === route.model_id);
      if (modelOption === undefined || !offered) {
        this.fail(execution, "model_unavailable", "The agent does not offer the requested model.", { model_id: route.model_id });
        return false;
      }
      // The agent's answer says which model it selected, perhaps under its own ID.
      if (modelOption.currentValue !== route.model_id) await connection.setConfigOption(acpSessionId, modelOption.id, route.model_id);
    }
    if (route.reasoning_effort != null) {
      // Model selection can change which efforts the agent offers.
      const effortOption = thoughtLevelConfigOption(session.configOptions);
      if (effortOption === undefined || !selectOptionsOf(effortOption).some((choice) => choice.value === route.reasoning_effort)) {
        this.fail(execution, "model_unavailable", `The agent does not offer the requested reasoning effort "${route.reasoning_effort}".`, { reasoning_effort: route.reasoning_effort });
        return false;
      }
      if (effortOption.currentValue !== route.reasoning_effort) await connection.setConfigOption(acpSessionId, effortOption.id, route.reasoning_effort);
    }
    const permissionMode = this.dependencies.configuration.agents[session.agentId]?.permission_mode;
    if (permissionMode !== undefined) {
      const modeOption = modeConfigOption(session.configOptions);
      if (modeOption !== undefined && selectOptionsOf(modeOption).some((choice) => choice.value === permissionMode)) {
        await connection.setConfigOption(acpSessionId, modeOption.id, permissionMode);
      } else if (session.modes?.availableModes.some((mode) => mode.id === permissionMode) === true) {
        await connection.setMode(acpSessionId, permissionMode);
      } else {
        // Running without it would run the agent in a mode its owner did not choose (security review M-8).
        this.fail(execution, "agent_unavailable", "The agent does not offer the permission mode chosen for it on this PC.", { permission_mode: permissionMode });
        return false;
      }
    }
    const agentInfo = connection.initializeResponse.agentInfo;
    this.dependencies.agentObservations.observeAgentVersion(session.agentId, agentInfo?.version ?? null);
    // The model the agent confirms, not the one asked for (R2-3); the prompt follows changes.
    execution.result.setAgent({ name: agentInfo?.name ?? session.agentId, version: agentInfo?.version ?? null, model_id: currentModelIdOf(session.configOptions) });
    execution.result.setAgentSetup(session.agentSetup);
    return true;
  }

  private async prompt(execution: TurnExecution, session: AcpLiveSession): Promise<void> {
    const { turn, result, events, stopSignal } = execution;
    const { connection, acpSessionId } = session;
    const mappingState = newUpdateMappingState(execution.result.agentRan.model_id);
    const pendingPermissions = new Set<(response: RequestPermissionResponse) => void>();
    const internalStop = new AbortController();
    // Changed from callbacks, so kept in an object the compiler does not narrow.
    const stopping: { graceTimer: NodeJS.Timeout | null; killedAfterGrace: boolean } = { graceTimer: null, killedAfterGrace: false };

    const permissionContext: PermissionContext = {
      profile: this.dependencies.configuration.permission_profiles[turn.permission_profile] ?? defaultPermissionProfile,
      workspace: session.workspace,
      allowedMcpServers: new Set(["dmw", ...session.skillServers]),
    };
    const onPermissionRequest = (request: RequestPermissionRequest): Promise<RequestPermissionResponse> => {
      const known = result.observeToolCall(toolCallObservation(request.toolCall, session.workspace));
      if (stopSignal.aborted || internalStop.signal.aborted) return Promise.resolve(cancelledAnswer);
      // Codex's approval names only the tool call's ID; its title came with the call itself.
      const toolCall = { ...request.toolCall, title: request.toolCall.title ?? (known.title === "" ? null : known.title) };
      const outcome = answerFor(decidePermission(toolCall, permissionContext, isMcpToolApproval(request)), request.options);
      if (outcome !== null) return Promise.resolve({ outcome });
      this.fail(execution, "permission_answer_impossible", "The agent offered no once option for the profile's answer.");
      internalStop.abort("cancel");
      return Promise.resolve(cancelledAnswer);
    };
    connection.attachSessionHandlers(acpSessionId, {
      onUpdate: (notification) => {
        applySessionUpdate(notification.update, {
          result,
          workspace: session.workspace,
          state: mappingState,
          emitProgress: (event) => { events.progress(event); },
          providerOutputArrived: () => { events.providerOutputArrived(); },
        });
      },
      onPermissionRequest: (request) =>
        new Promise((resolve) => {
          pendingPermissions.add(resolve);
          void onPermissionRequest(request).then((response) => {
            if (pendingPermissions.delete(resolve)) resolve(response);
          });
        }),
    });

    const beginStop = (): void => {
      if (stopping.graceTimer !== null) return;
      for (const resolve of pendingPermissions) resolve(cancelledAnswer);
      pendingPermissions.clear();
      void connection.cancel(acpSessionId).catch(() => undefined);
      stopping.graceTimer = setTimeout(() => {
        stopping.killedAfterGrace = true;
        void connection.terminate();
      }, this.dependencies.configuration.limits.cancel_grace_seconds * 1000);
    };
    stopSignal.addEventListener("abort", beginStop, { once: true });
    internalStop.signal.addEventListener("abort", beginStop, { once: true });

    if (stopSignal.aborted) {
      // Stopped before the prompt: nothing reached a provider.
      this.concludeStopped(execution);
      return;
    }
    await events.beforeProviderContact();
    result.raiseProviderContact("possible");
    try {
      const response = await connection.prompt(acpSessionId, turn.input.map((block) => ({ type: "text", text: block.text })));
      // The model the session ended the turn on is the one that ran, its usage too (R3-7).
      execution.result.setAgent({ ...execution.result.agentRan, model_id: mappingState.currentModelId });
      this.recordUsage(execution, session, response, mappingState.latestCumulativeCost);
      if (response.stopReason !== "cancelled") this.observeContextWindow(session, mappingState.contextWindow);
      this.concludeFromStopReason(execution, response);
    } catch (error) {
      if (isAborted(stopSignal) || stopping.killedAfterGrace) this.concludeStopped(execution);
      else this.failFromAgentError(execution, session, error);
      if (!connection.isAlive || stopping.killedAfterGrace) await this.dependencies.registry.discardLost(session.key);
    } finally {
      if (stopping.graceTimer !== null) clearTimeout(stopping.graceTimer);
      stopSignal.removeEventListener("abort", beginStop);
    }
  }

  /**
   * The window the agent stated last in the turn, for the model the session had confirmed
   * when it came. Never for the route as a whole (`model_id` `null`), which would make it a
   * fact about every model; a size while no model was confirmed gives none.
   */
  private observeContextWindow(session: AcpLiveSession, window: TurnWindow | null): void {
    if (window === null) return;
    this.dependencies.agentObservations.observeContextWindow(session.agentId, window.modelId, window.observation);
  }

  private concludeFromStopReason(execution: TurnExecution, response: PromptResponse): void {
    if (response.stopReason === "cancelled") {
      this.concludeStopped(execution);
      return;
    }
    execution.result.conclude({ outcome: "completed", stopReason: response.stopReason });
  }

  private concludeStopped(execution: TurnExecution): void {
    if (execution.stopSignal.aborted && stopReasonOf(execution.stopSignal) === "timeout") {
      this.fail(execution, "turn_timed_out", "The turn ran past its time limit.");
    } else {
      execution.result.conclude({ outcome: "cancelled" });
    }
  }

  private recordUsage(execution: TurnExecution, session: AcpLiveSession, response: PromptResponse, latestCost: AcpLiveSession["cumulativeCost"]): void {
    const before = session.cumulativeCost;
    const after = latestCost ?? null;
    const cost = before === undefined ? after : costDifference(before, after);
    session.cumulativeCost = after;
    const usage = response.usage ?? null;
    if (usage === null && cost === null) return;
    const agent = execution.result.agentRan;
    const record: UsageRecord = {
      route_kind: "agent",
      agent_name: agent.name,
      agent_version: agent.version,
      provider: null,
      model_id: agent.model_id,
      input_tokens: usage?.inputTokens ?? null,
      output_tokens: usage?.outputTokens ?? null,
      cached_input_tokens: usage?.cachedReadTokens ?? null,
      reasoning_tokens: usage?.thoughtTokens ?? null,
      cost,
      source: "agent_reported",
    };
    execution.result.addUsageRecord(record);
  }

  /** Keeps the agent's reason (F-2): a login request also marks the agent as not logged in. */
  private failFromAgentError(execution: TurnExecution, session: AcpLiveSession, error: unknown): void {
    const failure = describeAgentFailure(error, !session.connection.isAlive);
    this.dependencies.logger.log("warn", "acp_prompt_failed", {
      turn_id: execution.turn.turn_id,
      agent_id: session.agentId,
      reason: failure.reason,
      agent_error_code: failure.agentErrorCode,
    });
    if (failure.reason === "not_logged_in") {
      this.dependencies.agentObservations.observeStatus(session.agentId, "not_logged_in", "The agent asks for a login.");
      this.fail(execution, "agent_unavailable", failure.detail, failure.details);
    } else {
      this.fail(execution, "agent_failed", failure.detail, failure.details);
    }
  }

  private fail(execution: TurnExecution, code: Parameters<typeof createProblem>[0], detail: string, details: ProblemDetails = {}): void {
    execution.result.conclude({ outcome: "failed", problem: createProblem(code, detail, execution.startMessageId, details) });
  }
}

/** Read through a call, so an earlier check does not narrow it: the signal changes asynchronously. */
function isAborted(signal: AbortSignal): boolean {
  return signal.aborted;
}

const cancelledAnswer: RequestPermissionResponse = { outcome: { outcome: "cancelled" } };

