import type { PromptResponse, RequestPermissionRequest, RequestPermissionResponse } from "@agentclientprotocol/sdk";

import type { AgentObservations, LoginCheck } from "../../capabilities/agentObservations.js";
import type { JournaledAgentSession } from "../../journal/turnJournal.js";
import type { TurnWindow } from "./contextWindows.js";
import { defaultPermissionProfile } from "../../config/builtInProfiles.js";
import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
import type { Logger } from "../../logging/logger.js";
import type { AgentRoute, UsageRecord } from "../../protocol/messages.js";
import { createProblem, type ProblemDetails } from "../../protocol/problems.js";
import { WorkingFolderInUseError } from "../../workspaces/workingFolders.js";
import { concludeStopped, promptTexts, type TurnExecution, type TurnRoute } from "../turnRoute.js";
import { boxAccessOf } from "../../workspaces/boxAccess.js";
import { answerFor, decidePermission, isMcpToolApproval, type PermissionContext } from "./permissionAnswers.js";
import {
  AgentNotInstalledError,
  currentModelIdOf,
  currentReasoningEffortOf,
  isAuthenticationRequired,
  currentModeOf,
  LoginRefusedError,
  modeConfigOption,
  modelConfigOption,
  openAcpSession,
  PersonalSetupRefusedError,
  selectOptionsOf,
  SessionNotReopenedError,
  SessionOpenFailedError,
  thoughtLevelConfigOption,
  type AcpSessionOpenerDependencies,
} from "./acpSessionOpener.js";
import { permissionModeChoice } from "./permissionModes.js";
import type { AcpLiveSession, AcpSessionRegistry } from "./acpSessionRegistry.js";
import { effectiveAgentSetup } from "./adapterLaunch.js";
import { AgentAnswerTimeoutError, type AnswerLimit } from "./acpAgentConnection.js";
import type { SessionOpenStage } from "../../protocol/problems.js";
import { describeAgentFailure, describeSessionOpenFailure, type ProgramThatRan } from "./agentFailure.js";
import { checkedAgentIdentity, reportedProgram, type ReportedAgentIdentity } from "./agentIdentity.js";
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
    const prepared = await this.prepareSession(execution, route);
    if (prepared.kind === "concluded") return;
    const { session } = prepared;
    execution.events.agentSessionOpened(session.acpSessionId);
    this.dependencies.registry.startTurn(session);
    try {
      if (!(await this.selectedModelAndMode(execution, session, route))) return;
      await this.prompt(execution, session);
    } finally {
      session.connection.detachSessionHandlers(session.acpSessionId);
      this.dependencies.registry.endTurn(session);
      const mode = execution.turn.agent_session.mode;
      if (mode === "isolated" || mode === "resume") await this.dependencies.registry.close(session.key);
    }
  }

  private async prepareSession(execution: TurnExecution, route: AgentRoute): Promise<SessionPreparation> {
    const { turn, result } = execution;
    const existing = this.dependencies.registry.get(turn.agent_session.key);
    if (turn.agent_session.mode === "continue") {
      if (existing !== undefined) return { kind: "ready", session: existing };
      this.fail(execution, "agent_session_unavailable", "The agent session ended before the turn started.");
      return { kind: "concluded" };
    }
    const reopen = turn.agent_session.mode === "resume" ? this.journaledSession(turn.agent_session.resumes, route.agent_id) : null;
    if (reopen === undefined) {
      this.fail(execution, "agent_session_unavailable", "This PC has no session of this agent to resume.");
      result.raiseProviderContact("none");
      return { kind: "concluded" };
    }
    const { agentObservations } = this.dependencies;
    // Begun before the request; an open session alone shows no login, a refusal for one does.
    const agent = this.dependencies.configuration.agents[route.agent_id];
    const login = agentObservations.beginLoginCheck(route.agent_id, agent === undefined ? undefined : effectiveAgentSetup(agent, turn.agent_setup));
    try {
      // Its earlier session, still closing, holds the Thread's and agent's folder until it has ended.
      await this.dependencies.registry.closingOf(turn.thread_id, route.agent_id);
      const session = await openAcpSession(turn, route.agent_id, this.dependencies, reopen, execution.stopSignal, execution.box);
      this.dependencies.registry.add(session);
      return { kind: "ready", session };
    } catch (error) {
      // Stopped while the session opened: the opening's failure is the Stop's, and nothing reached a provider.
      if (isAborted(execution.stopSignal)) {
        concludeStopped(execution);
      } else if (error instanceof LoginRefusedError) {
        login.observe({ call: error.call, outcome: "auth_required" });
        this.fail(execution, "agent_unavailable", "The agent is not logged in.", { reason: "not_logged_in", agent_id: route.agent_id });
      } else if (error instanceof AgentNotInstalledError) {
        agentObservations.observeStatus(route.agent_id, "not_installed", error.message);
        this.fail(execution, "agent_unavailable", "The agent adapter is not installed.", { reason: "not_installed", agent_id: route.agent_id });
      } else if (error instanceof PersonalSetupRefusedError) {
        // What it would have run with, so the person sees the setup and, for their own one, can try DMW only.
        result.setAgentSetup(error.agentSetup);
        const { refusal } = error;
        this.fail(execution, "configuration_invalid", personalSetupRefusalDetail(refusal), { refusal: refusal.kind, ...(refusal.file === null ? {} : { file: refusal.file }) });
      } else if (error instanceof WorkingFolderInUseError || error instanceof SessionNotReopenedError) {
        this.fail(execution, "agent_session_unavailable", error.message);
      } else if (error instanceof SessionOpenFailedError) {
        this.failOpening(execution, route.agent_id, error.stage, error.failure);
      } else {
        // Not the agent's answer: the connector's own step before the program ran (its folder, its setup files).
        this.dependencies.logger.log("warn", "acp_session_prepare_failed", { turn_id: turn.turn_id, agent_id: route.agent_id, error: error instanceof Error ? error.name : typeof error });
        this.fail(execution, "agent_failed", "The connector could not prepare the agent's session on this PC.");
      }
      result.raiseProviderContact("none");
      return { kind: "concluded" };
    }
  }

  /** The session did not open at `stage`: the turn and the log say where and why (CN-12). */
  private failOpening(execution: TurnExecution, agentId: string, stage: SessionOpenStage, error: unknown): void {
    const failure = describeSessionOpenFailure(stage, error, this.programThatRan(agentId));
    this.dependencies.logger.log("warn", "acp_session_open_failed", { turn_id: execution.turn.turn_id, agent_id: agentId, ...failure.details, detail: failure.detail, agent_message: failure.agentMessage });
    this.fail(execution, "agent_failed", failure.detail, failure.details);
  }

  /**
   * CN-5 step 4 within the opening's limit and under the turn's Stop. A Stop, or an agent silent
   * past the limit, ends the session and its tree; the agent's refusal is told as an opening's.
   */
  private async selectedModelAndMode(execution: TurnExecution, session: AcpLiveSession, route: AgentRoute): Promise<boolean> {
    if (isAborted(execution.stopSignal)) {
      concludeStopped(execution);
      return false;
    }
    try {
      return await this.selectModelAndMode(execution, session, route);
    } catch (error) {
      const stopped = isAborted(execution.stopSignal);
      if (stopped) concludeStopped(execution);
      else this.failOpening(execution, session.agentId, "session_config", error);
      if (stopped || error instanceof AgentAnswerTimeoutError) await this.dependencies.registry.discardLost(session.key);
      return false;
    }
  }

  /** The program the agent's adapter ran, as discovery found it for the PC's page; `null` when none is known. */
  private programThatRan(agentId: string): ProgramThatRan | null {
    const check = this.dependencies.agentObservations.discoveredProgram(agentId);
    const reported = check?.kind === "found" ? reportedProgram(check) : null;
    if (check === null || reported === null) return null;
    return { agentId, name: check.program.name, choice: reported.choice, version: reported.version, testedVersion: reported.tested_version };
  }

  /** The agent's own ID of the session a `resume` turn continues; `undefined` when this PC never ran it with this agent. */
  private journaledSession(sessionKey: string | null | undefined, agentId: string): string | undefined {
    const journaled = sessionKey === null || sessionKey === undefined ? undefined : this.dependencies.agentSessions.agentSessionOf(sessionKey);
    return journaled?.agentId === agentId ? journaled.agentSessionId : undefined;
  }

  /** CN-5 step 4: select the requested model, effort and the Run's permission mode (TA-3), before any prompt. */
  private async selectModelAndMode(execution: TurnExecution, session: AcpLiveSession, route: AgentRoute): Promise<boolean> {
    const { connection, acpSessionId } = session;
    const limit: AnswerLimit = { milliseconds: this.dependencies.configuration.limits.agent_session_open_timeout_seconds * 1000, stopSignal: execution.stopSignal };
    if (execution.turn.agent_session.mode !== "continue") this.dependencies.agentObservations.observeSession(session.agentId, session.configOptions, session.agentSetup.setup);
    const modelOption = modelConfigOption(session.configOptions);
    if (route.model_id !== null) {
      const offered = modelOption !== undefined && selectOptionsOf(modelOption).some((choice) => choice.value === route.model_id);
      if (modelOption === undefined || !offered) {
        this.fail(execution, "model_unavailable", "The agent does not offer the requested model.", { model_id: route.model_id });
        return false;
      }
      // The agent's answer says which model it selected, perhaps under its own ID.
      if (modelOption.currentValue !== route.model_id) await connection.setConfigOption(acpSessionId, modelOption.id, route.model_id, limit);
    }
    // Model selection can change which efforts the agent offers: read them only now.
    const effortOption = thoughtLevelConfigOption(session.configOptions);
    const offeredEfforts = effortOption === undefined ? [] : selectOptionsOf(effortOption).map((choice) => choice.value);
    if (route.reasoning_effort != null && !offeredEfforts.includes(route.reasoning_effort)) {
      this.fail(execution, "model_unavailable", `The agent does not offer the requested reasoning effort "${route.reasoning_effort}".`, { reasoning_effort: route.reasoning_effort });
      return false;
    }
    // The Run's own level, else "Standard"'s first level this session offers, else the agent's own (F106).
    const effort = route.reasoning_effort ?? route.preferred_reasoning_efforts?.find((level) => offeredEfforts.includes(level));
    if (effortOption !== undefined && effort !== undefined && effortOption.currentValue !== effort) await connection.setConfigOption(acpSessionId, effortOption.id, effort, limit);
    if (!(await this.selectPermissionMode(execution, session, limit))) return false;
    const agentInfo = connection.initializeResponse.agentInfo;
    this.dependencies.agentObservations.observeAgentVersion(session.agentId, agentInfo?.version ?? null);
    // The model the agent confirms, not the one asked for (R2-3); the prompt follows changes.
    this.setAgentRan(execution, session, { name: agentInfo?.name, version: agentInfo?.version, modelId: currentModelIdOf(session.configOptions) });
    execution.result.setAgentSetup(session.agentSetup);
    return true;
  }

  /** The agent's mode of the kind the Run chose (TA-3; "auto_review" from a server that predates the choice), before any prompt. */
  private async selectPermissionMode(execution: TurnExecution, session: AcpLiveSession, limit: AnswerLimit): Promise<boolean> {
    const modeOption = modeConfigOption(session.configOptions);
    const offered = modeOption !== undefined ? selectOptionsOf(modeOption).map((choice) => choice.value) : (session.modes?.availableModes.map((mode) => mode.id) ?? []);
    // Named in a refusal: the web app tells it from a 0.1.14 or 0.1.15 connector's refusal of its owner's own mode.
    const kind = execution.turn.permission_mode ?? "auto_review";
    const choice = permissionModeChoice(kind, session.permissionModes, offered);
    if ("refuse" in choice) {
      this.fail(execution, "agent_unavailable", "The agent does not offer the permission mode this Run chose.", { reason: "permission_mode_unavailable", agent_id: session.agentId, permission_mode: kind });
      return false;
    }
    if (!("select" in choice)) return true;
    if (modeOption === undefined) {
      await session.connection.setMode(session.acpSessionId, choice.select, limit);
      return true;
    }
    // The agent may take a mode and fall back to another, as Claude Code's Auto does for an LLM without it (Sol R1 F2):
    // the turn runs only in the mode the agent then states.
    const stated = modeOption.currentValue === choice.select ? session.configOptions : await session.connection.setConfigOption(session.acpSessionId, modeOption.id, choice.select, limit);
    if (currentModeOf(stated) === choice.select) return true;
    this.fail(execution, "agent_unavailable", "The agent did not take the permission mode this Run chose.", { reason: "permission_mode_unavailable", agent_id: session.agentId, permission_mode: kind });
    return false;
  }

  /** What the Run is told of the agent that ran, its usage too: checked identity (D-4); the agent's own text goes to the PC's log. */
  private setAgentRan(execution: TurnExecution, session: AcpLiveSession, reported: ReportedAgentIdentity): void {
    // The level that runs, as the agent confirms it: "Standard" may have run a lower one (F106).
    const { identity, unchecked } = checkedAgentIdentity({ ...reported, reasoningEffort: currentReasoningEffortOf(session.configOptions) }, session.agentId);
    if (Object.keys(unchecked).length > 0) this.dependencies.logger.log("info", "acp_agent_identity_unchecked", { turn_id: execution.turn.turn_id, agent_id: session.agentId, ...unchecked });
    execution.result.setAgent(identity);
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
      box: boxAccessOf(execution.box),
      workspace: session.namedFolder,
      allowedMcpServers: new Set(["dmw", ...session.skillServers]),
      commandsSandboxed: session.commandsSandboxed,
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
      concludeStopped(execution);
      return;
    }
    await events.beforeProviderContact();
    result.raiseProviderContact("possible");
    const login = this.dependencies.agentObservations.beginLoginCheck(session.agentId, session.agentSetup.setup);
    try {
      const response = await connection.prompt(acpSessionId, promptTexts(execution).map((text) => ({ type: "text", text })));
      login.observe({ call: "session/prompt", outcome: response.stopReason === "cancelled" ? "cancelled" : "answered" });
      // The model the session ended the turn on is the one that ran, its usage too (R3-7).
      const ran = execution.result.agentRan;
      this.setAgentRan(execution, session, { name: ran.name, version: ran.version, modelId: mappingState.currentModelId });
      this.recordUsage(execution, session, response, mappingState.latestCumulativeCost);
      if (response.stopReason !== "cancelled") this.observeContextWindow(session, mappingState.contextWindow);
      this.concludeFromStopReason(execution, response);
    } catch (error) {
      if (isAborted(stopSignal) || stopping.killedAfterGrace) concludeStopped(execution);
      else this.failFromAgentError(execution, session, error, login);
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
      concludeStopped(execution);
      return;
    }
    execution.result.conclude({ outcome: "completed", stopReason: response.stopReason });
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

  /**
   * Keeps the agent's reason (F-2), naming the agent so the Run can offer its fix on the PC's page, such as signing in
   * with another account at a usage limit. The check begun before the prompt gets only the raw outcome: a reason read
   * from the error's words is the turn's diagnostic, never account evidence.
   */
  private failFromAgentError(execution: TurnExecution, session: AcpLiveSession, error: unknown, login: LoginCheck): void {
    login.observe({ call: "session/prompt", outcome: isAuthenticationRequired(error) ? "auth_required" : "failed" });
    const failure = describeAgentFailure(error, !session.connection.isAlive);
    const details = { ...failure.details, agent_id: session.agentId };
    this.dependencies.logger.log("warn", "acp_prompt_failed", {
      turn_id: execution.turn.turn_id,
      agent_id: session.agentId,
      reason: failure.reason,
      agent_error_code: failure.agentErrorCode,
      agent_message: failure.agentMessage,
    });
    if (failure.reason === "not_logged_in") {
      this.fail(execution, "agent_unavailable", failure.detail, details);
    } else {
      this.fail(execution, "agent_failed", failure.detail, details);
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

