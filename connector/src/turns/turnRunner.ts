import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { ServerOrigin } from "../config/serverOrigin.js";
import type { ApprovalLevel, ToolConsentGate } from "../tools/consent/toolConsent.js";
import type { AcceptedTurn, AgentJournalTurnRecord, JournalTurnRecord } from "../journal/journalTypes.js";
import type { TurnJournal } from "../journal/turnJournal.js";
import type { Logger } from "../logging/logger.js";
import { buildConnectorMessage } from "../protocol/envelope.js";
import {
  isToolRunStart,
  type AgentSessionClosedReason,
  type ConnectorToServerMessage,
  type McpAccess,
  type RunningTurnState,
  type ServerMessageOfType,
  type ToolRunRuntimeIdentity,
  type ToolRunStart,
  type TurnFinished,
  type TurnFinishedPayload,
  type TurnStart,
  type TurnStartPayload,
} from "../protocol/messages.js";
import { createProblem } from "../protocol/problems.js";
import type { AgentSlots, SessionDirectory } from "../routes/sessionDirectory.js";
import type { TurnRoute, TurnStopReason } from "../routes/turnRoute.js";
import type { ToolRunner } from "../tools/toolRunner.js";
import type { ToolRunResult } from "../tools/toolRunTypes.js";
import { httpOutputUploader } from "./toolOutputUpload.js";
import { httpFileSetReader } from "./fileSetRead.js";
import { ProgressBatcher } from "./progressBatcher.js";
import { resentResultOf } from "./resentResults.js";
import { admitToolTurn } from "./toolTurnAdmission.js";
import { interruptedToolTurnResult, runIdentity, toolTurnFinished } from "./toolTurnResult.js";
import { toolRunSpecificationOf } from "./toolTurnSpecification.js";
import { admitTurn, takesAgentSlot, type AdmissionContext, type TurnAdmission } from "./turnAdmission.js";
import { sessionUseOf, TurnResultBuilder } from "../routes/turnResultBuilder.js";
import { BoxNotReady, type RunBoxes } from "../workspaces/runBoxes.js";

/** Where the runner's messages go; the hub drops them while offline (CN-12 resends what matters). */
export interface OutboundMessages {
  send(message: ConnectorToServerMessage): void;
}

export interface TurnRunnerDependencies {
  readonly configuration: ConnectorConfiguration;
  /** The paired server; URLs a turn names elsewhere are refused (security review M-5). */
  readonly serverOrigin: ServerOrigin;
  readonly journal: TurnJournal;
  readonly routes: { readonly agent: TurnRoute; readonly apiKey: TurnRoute };
  /** Runs tool turns (processes.md P-6); they arrive only with feature `tool_runs/2`. */
  readonly tools: ToolRunner;
  /** The PC owner's consent to each tool version (security review H-1). */
  readonly toolConsent: ToolConsentGate;
  readonly sessions: SessionDirectory;
  readonly agentIsReady: AdmissionContext["agentIsReady"];
  /** The agent slots a turn needs (CN-14). */
  readonly agentSlots: AgentSlots;
  /** Whether the server agreed to `tool_model_provisioning/1`, so a model's download goes out as progress. */
  readonly reportsModelDownload: () => boolean;
  readonly outbound: OutboundMessages;
  /** Each Run's box (threads.md T-3c): opened before the route runs, kept when the turn ends. */
  readonly runBoxes: RunBoxes;
  readonly logger: Logger;
}

interface RunningTurn {
  readonly turn: TurnStartPayload;
  readonly stop: AbortController;
  state: RunningTurnState;
}

/**
 * The turn lifecycle on the connector (connector.md "States and lifecycle"): admission,
 * journaling before acceptance and before provider contact, execution through a route or
 * the tool runner, the result journaled until acknowledged. A turn ID is never started
 * twice, whether it is an agent turn or a tool turn.
 */
export class TurnRunner {
  private readonly running = new Map<string, RunningTurn>();
  private readonly finished = new Set<Promise<void>>();
  /** Each live session's MCP credential from the turn that opened it, so a continued session fetches its turn's skills too (T-3c). */
  private readonly sessionAccess = new Map<string, McpAccess>();
  /** Set by `drain`: no new turn is accepted. */
  private draining = false;

  constructor(private readonly dependencies: TurnRunnerDependencies) {}

  handleTurnStart(message: ServerMessageOfType<"turn.start">): void {
    const { journal, outbound } = this.dependencies;
    const turn = message.payload;
    const known = journal.find(turn.turn_id);
    if (known !== undefined) {
      outbound.send(buildConnectorMessage("turn.status", { turn_id: turn.turn_id, state: known.state }, message.message_id));
      return;
    }
    // While draining, a new turn is busy: the server keeps it queued and offers it again (T-5).
    const admission: TurnAdmission = this.draining
      ? { kind: "reject", code: "connector_busy", detail: "The connector is stopping for an update.", retriable: true }
      : this.admit(turn);
    if (admission.kind === "reject") {
      this.dependencies.logger.log("info", "turn_rejected", { turn_id: turn.turn_id, code: admission.code });
      outbound.send(
        buildConnectorMessage(
          "turn.rejected",
          {
            turn_id: turn.turn_id,
            attempt: turn.attempt,
            retriable: admission.retriable,
            problem: createProblem(admission.code, admission.detail, message.message_id),
            ...(admission.pendingApproval === undefined ? {} : { pending_approval: admission.pendingApproval }),
          },
          message.message_id,
        ),
      );
      return;
    }
    journal.recordAccepted(this.acceptedTurnOf(turn, message.message_id));
    outbound.send(buildConnectorMessage("turn.accepted", { turn_id: turn.turn_id, attempt: turn.attempt }, message.message_id));
    // In the same step as admission, so the slot it saw is the one it takes (CN-14).
    if (takesAgentSlot(turn)) this.dependencies.agentSlots.claim(turn.agent_session.key, this.sessionsInUse());
    const execution = isToolRunStart(turn) ? this.executeToolTurn(turn, message.message_id) : this.execute(turn, message.message_id);
    this.finished.add(execution);
    void execution.finally(() => this.finished.delete(execution));
  }

  handleTurnCancel(message: ServerMessageOfType<"turn.cancel">): void {
    const { turn_id: turnId } = message.payload;
    const running = this.running.get(turnId);
    const journaled = this.dependencies.journal.stateOf(turnId);
    let state: "cancelling" | "already_finished" | "unknown" = "unknown";
    if (running !== undefined) {
      if (running.state !== "cancelling") {
        this.dependencies.journal.markCancelling(turnId);
        running.state = "cancelling";
        running.stop.abort("cancel" satisfies TurnStopReason);
      }
      state = "cancelling";
    } else if (journaled === "finishing" || journaled === "delivered") {
      state = "already_finished";
    }
    this.dependencies.outbound.send(buildConnectorMessage("turn.cancel.ack", { turn_id: turnId, state }, message.message_id));
  }

  handleTurnFinishedAck(message: ServerMessageOfType<"turn.finished.ack">): void {
    this.dependencies.journal.markDelivered(message.payload.turn_id);
  }

  async handleAgentSessionClose(message: ServerMessageOfType<"agent_session.close">): Promise<void> {
    this.sessionAccess.delete(message.payload.session_key);
    await this.dependencies.sessions.close(message.payload.session_key);
    this.dependencies.outbound.send(
      buildConnectorMessage("agent_session.closed", { session_key: message.payload.session_key, reason: "closed_by_server" }, message.message_id),
    );
  }

  /** A session the connector lost or gave up by itself (an adapter exit, or `evicted` for another session, CN-14). */
  reportSessionClosed(sessionKey: string, reason: AgentSessionClosedReason): void {
    this.sessionAccess.delete(sessionKey);
    this.dependencies.logger.log("info", "agent_session_closed", { session_key: sessionKey, reason });
    this.dependencies.outbound.send(buildConnectorMessage("agent_session.closed", { session_key: sessionKey, reason }));
  }

  /** Every journaled, unacknowledged result again (on reconnect, and periodically); an earlier run's only in DMW's checked words. */
  resendPendingResults(): void {
    const { journal } = this.dependencies;
    for (const result of journal.pendingResults()) {
      const resent = journal.isEarlierRunResult(result.turn_id) ? resentResultOf(result) : result;
      this.dependencies.outbound.send(buildConnectorMessage("turn.finished", resent));
    }
  }

  runningTurns(): { turn_id: string; state: RunningTurnState }[] {
    return [...this.running.values()].map((running) => ({ turn_id: running.turn.turn_id, state: running.state }));
  }

  /** The agent turn running here whose `run_tool` call asked for this tool turn (`called_in`), or `null`. */
  private parentAgentTurnOf(turn: ToolRunStart): TurnStart | null {
    const parent = turn.called_in == null ? undefined : this.running.get(turn.called_in)?.turn;
    return parent === undefined || isToolRunStart(parent) ? null : parent;
  }

  /**
   * The level a tool turn follows (connector.md TA-3): the permission mode its agent turn's
   * session is in now; a tool turn no agent turn running here asked for asks.
   */
  private approvalLevelOf(turn: ToolRunStart): ApprovalLevel {
    const parent = this.parentAgentTurnOf(turn);
    const session = parent === null ? undefined : this.dependencies.sessions.find(parent.agent_session.key);
    return session?.neverAsks === true ? "never_asks" : "asks";
  }

  /**
   * Accepts no new turn from now on, and resolves once every running turn has finished and
   * journaled its result: then the connector can stop without cancelling one (an update).
   */
  async drain(): Promise<void> {
    this.draining = true;
    while (this.finished.size > 0) await Promise.all([...this.finished]);
  }

  /** Stops every running turn and waits until each has journaled its result. */
  async stopAll(): Promise<void> {
    for (const running of this.running.values()) running.stop.abort("cancel" satisfies TurnStopReason);
    await Promise.all([...this.finished]);
  }

  private admit(turn: TurnStartPayload): TurnAdmission {
    const { configuration, tools } = this.dependencies;
    if (isToolRunStart(turn)) {
      return admitToolTurn(turn, {
        configuration,
        serverOrigin: this.dependencies.serverOrigin,
        runtimeAvailable: (runtime) => tools.identityOf(runtime) !== undefined,
        runtimeFiles: (runtime) => {
          const suffix = tools.toolFileSuffixOf(runtime);
          return suffix === undefined ? undefined : { suffix, launcherNames: tools.launcherNamesOf(runtime) };
        },
        consent: (toolTurn) => this.dependencies.toolConsent.check(toolTurn, this.approvalLevelOf(toolTurn)),
        runningToolRunCount: [...this.running.values()].filter((running) => isToolRunStart(running.turn)).length,
      });
    }
    // A turn that continues an open session claims no slot: a lowered limit reaches the open
    // sessions here instead (CN-14). One that takes a slot waits in its claim for those giving way.
    if (!takesAgentSlot(turn)) this.dependencies.agentSlots.fitLimit(this.sessionsInUse());
    return admitTurn(turn, {
      configuration,
      serverOrigin: this.dependencies.serverOrigin,
      sessions: this.dependencies.sessions,
      agentIsReady: this.dependencies.agentIsReady,
      agentSlotAvailable: this.dependencies.agentSlots.available(this.sessionsInUse()),
    });
  }

  /** The agent sessions turns run in here, from acceptance on: none of them gives way (CN-14). */
  private sessionsInUse(): ReadonlySet<string> {
    const keys = new Set<string>();
    for (const running of this.running.values()) {
      if (!isToolRunStart(running.turn)) keys.add(running.turn.agent_session.key);
    }
    return keys;
  }

  private acceptedTurnOf(turn: TurnStartPayload, startMessageId: string): AcceptedTurn {
    const common = { turnId: turn.turn_id, attempt: turn.attempt, threadId: turn.thread_id, startMessageId };
    if (isToolRunStart(turn)) {
      return { ...common, turnKind: "tool", routeName: turn.route.runtime, runDigest: turn.run.run_digest, runtime: this.runtimeIdentityOf(turn) };
    }
    return {
      ...common,
      turnKind: "agent",
      routeName: turn.route.kind === "agent" ? turn.route.agent_id : turn.route.route_id,
      sessionKey: turn.agent_session.key,
      sessionMode: turn.agent_session.mode,
    };
  }

  /**
   * Admission already checked that this PC offers the runtime. The SDK the turn brought and an
   * embedding tool's model are part of what ran; the SDK's digest is known once it is staged.
   */
  private runtimeIdentityOf(turn: ToolRunStart): ToolRunRuntimeIdentity {
    const runtime = this.dependencies.tools.identityOf(turn.run.runtime);
    if (runtime === undefined) throw new Error("A tool turn was admitted for a runtime this PC does not offer.");
    return runIdentity(runtime, turn, null);
  }

  /**
   * A tool turn (processes.md P-6): journaled `running` before its process starts, run by
   * the tool runner under the tool's own limits (its wall time included), then reported.
   * A tool contacts no provider: it uses no model, or loads a local one from the model
   * folder. Provider contact stays `none`.
   */
  private async executeToolTurn(turn: ToolRunStart, startMessageId: string): Promise<void> {
    const { journal, tools, configuration, logger } = this.dependencies;
    const running: RunningTurn = { turn, stop: new AbortController(), state: "accepted" };
    this.running.set(turn.turn_id, running);
    const startedAt = new Date();
    logger.log("info", "turn_started", { turn_id: turn.turn_id, route_kind: turn.route.kind, runtime: turn.route.runtime });
    // The tool's count of its work, for the step's progress bar (F67): lossy, as all progress.
    const progress = new ProgressBatcher(configuration.limits.progress_flush_milliseconds, (batch) => {
      this.dependencies.outbound.send(
        buildConnectorMessage("turn.progress", { turn_id: turn.turn_id, progress_sequence: batch.progressSequence, events: [...batch.events] }),
      );
    });
    let result: ToolRunResult | null = null;
    try {
      journal.markRunning(turn.turn_id);
      if (running.state === "accepted") running.state = "running";
      const upload = turn.output_upload;
      const uploader = upload === undefined || upload === null ? null : httpOutputUploader(upload, turn.run.limits.timeout_seconds * 1000);
      const reader = turn.file_read == null ? null : httpFileSetReader(turn.file_read, turn.run.limits.timeout_seconds * 1000);
      result = await tools.run(toolRunSpecificationOf(turn, configuration), running.stop.signal, uploader, reader, (reported) => {
        if (reported.kind === "work") progress.add({ kind: "work_progress", done: reported.done, total: reported.total });
        else if (this.dependencies.reportsModelDownload()) progress.add({ kind: "model_download", received_bytes: reported.receivedBytes, finished: reported.finished });
      });
    } catch (error) {
      logger.log("error", "tool_runner_threw", { turn_id: turn.turn_id, error_name: (error as Error).name });
    } finally {
      progress.flush();
      progress.close();
    }
    const runtime = this.dependencies.tools.identityOf(turn.run.runtime);
    if (runtime === undefined) throw new Error("A tool turn was admitted for a runtime this PC does not offer.");
    this.deliver(toolTurnFinished({ turn, result, runtime, startMessageId, startedAt }));
  }

  /** Journals a finished turn's result until it is acknowledged, then sends it. */
  private deliver(finished: TurnFinishedPayload): void {
    const { journal, logger, outbound } = this.dependencies;
    journal.recordResult(finished.turn_id, finished);
    this.running.delete(finished.turn_id);
    logger.log("info", "turn_finished", { turn_id: finished.turn_id, outcome: finished.outcome, provider_contact: finished.provider_contact });
    outbound.send(buildConnectorMessage("turn.finished", finished));
  }

  private async execute(turn: TurnStart, startMessageId: string): Promise<void> {
    const { journal, configuration, logger } = this.dependencies;
    const running: RunningTurn = { turn, stop: new AbortController(), state: "accepted" };
    this.running.set(turn.turn_id, running);
    const result = new TurnResultBuilder(turn);
    const progress = new ProgressBatcher(configuration.limits.progress_flush_milliseconds, (batch) => {
      this.dependencies.outbound.send(
        buildConnectorMessage("turn.progress", { turn_id: turn.turn_id, progress_sequence: batch.progressSequence, events: [...batch.events] }),
      );
    });
    const timeout = setTimeout(() => {
      if (running.state !== "cancelling") running.state = "cancelling";
      running.stop.abort("timeout" satisfies TurnStopReason);
    }, turn.limits.timeout_seconds * 1000);
    let outputSeen = false;
    const route = turn.route.kind === "agent" ? this.dependencies.routes.agent : this.dependencies.routes.apiKey;
    logger.log("info", "turn_started", { turn_id: turn.turn_id, route_kind: turn.route.kind, session_mode: turn.agent_session.mode });
    try {
      // In the slot admission claimed for it: once the idle session giving way has ended (CN-14).
      const givingWay = takesAgentSlot(turn) ? this.dependencies.agentSlots.givingWay(turn.agent_session.key) : null;
      if (givingWay !== null) await givingWay;
      if (turn.mcp !== null) this.sessionAccess.set(turn.agent_session.key, turn.mcp);
      const box = await this.dependencies.runBoxes.open(turn, running.stop.signal, turn.mcp ?? this.sessionAccess.get(turn.agent_session.key) ?? null);
      await route.run({
        turn,
        startMessageId,
        result,
        stopSignal: running.stop.signal,
        box,
        events: {
          progress: (event) => { progress.add(event); },
          beforeProviderContact: () => {
            journal.markProviderContactPossible(turn.turn_id);
            if (running.state === "accepted") running.state = "running";
            return Promise.resolve();
          },
          agentSessionOpened: (agentSessionId) => {
            journal.recordAgentSession(turn.turn_id, agentSessionId);
          },
          providerOutputArrived: () => {
            if (outputSeen) return;
            outputSeen = true;
            result.raiseProviderContact("confirmed");
            journal.markProviderContactConfirmed(turn.turn_id);
          },
        },
      });
    } catch (error) {
      logger.log("error", "turn_route_threw", { turn_id: turn.turn_id, error_name: (error as Error).name });
      const problem = error instanceof BoxNotReady
        ? createProblem("agent_session_unavailable", `The Run's folder could not be made ready for this turn: ${error.message}`, startMessageId)
        : createProblem("internal_error", "The connector failed while running the turn.", startMessageId);
      if (!result.isConcluded) result.conclude({ outcome: "failed", problem });
    } finally {
      this.dependencies.runBoxes.close(turn.turn_id);
      clearTimeout(timeout);
      progress.flush();
      progress.close();
      // An API-key turn's slot, or one claimed for a session that never opened, is free again.
      if (takesAgentSlot(turn)) this.dependencies.agentSlots.release(turn.agent_session.key);
    }
    if (!result.isConcluded) {
      result.conclude({ outcome: "failed", problem: createProblem("internal_error", "The route ended without a result.", startMessageId) });
    }
    this.deliver(result.build());
  }
}

/** The result of a turn that was accepted but not finished when the connector stopped (CN-12). */
export function interruptedTurnResult(record: JournalTurnRecord, now: Date = new Date()): TurnFinishedPayload {
  return record.turn_kind === "tool" ? interruptedToolTurnResult(record, now) : interruptedAgentTurnResult(record, now);
}

/**
 * An agent turn's process died with the connector. A turn journaled as `accepted` never
 * reached a provider; any later state may have (Q-53 proposes reporting `none` for the
 * first, as done here).
 */
function interruptedAgentTurnResult(record: AgentJournalTurnRecord, now: Date): TurnFinished {
  const finishedAt = now.toISOString();
  return {
    turn_id: record.turn_id,
    attempt: record.attempt,
    outcome: "failed",
    stop_reason: null,
    agent_messages: [],
    local_tool_calls: [],
    usage: { records: [], total: { input_tokens: null, output_tokens: null, cached_input_tokens: null, reasoning_tokens: null, cost: null } },
    agent: { name: record.route_name, version: null, model_id: null },
    session_use: sessionUseOf(record.session_mode),
    agent_compacted_context: false,
    provider_contact: record.state === "accepted" ? "none" : record.provider_contact === "none" ? "possible" : record.provider_contact,
    problem: createProblem("turn_interrupted", "The connector stopped during the turn.", record.start_message_id),
    started_at: record.accepted_at,
    finished_at: finishedAt,
  };
}
