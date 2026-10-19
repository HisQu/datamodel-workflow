import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { JournalTurnRecord } from "../journal/journalTypes.js";
import type { TurnJournal } from "../journal/turnJournal.js";
import type { Logger } from "../logging/logger.js";
import { buildConnectorMessage } from "../protocol/envelope.js";
import type {
  AgentSessionClosedReason,
  ConnectorToServerMessage,
  RunningTurnState,
  ServerMessageOfType,
  TurnFinished,
  TurnStart,
} from "../protocol/messages.js";
import { createProblem } from "../protocol/problems.js";
import type { SessionDirectory } from "../routes/sessionDirectory.js";
import type { TurnRoute, TurnStopReason } from "../routes/turnRoute.js";
import { ProgressBatcher } from "./progressBatcher.js";
import { admitTurn } from "./turnAdmission.js";
import { TurnResultBuilder } from "./turnResultBuilder.js";

/** Where the runner's messages go; the hub drops them while offline (CN-12 resends what matters). */
export interface OutboundMessages {
  send(message: ConnectorToServerMessage): void;
}

export interface TurnRunnerDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly journal: TurnJournal;
  readonly routes: { readonly agent: TurnRoute; readonly apiKey: TurnRoute };
  readonly sessions: SessionDirectory;
  readonly agentIsReady: (agentId: string) => boolean;
  readonly agentProcessCount: () => number;
  readonly outbound: OutboundMessages;
  readonly logger: Logger;
}

interface RunningTurn {
  readonly turn: TurnStart;
  readonly stop: AbortController;
  state: RunningTurnState;
}

/**
 * The turn lifecycle on the connector (connector.md "States and lifecycle"): admission,
 * journaling before acceptance and before provider contact, execution through a route,
 * the result journaled until acknowledged. A turn ID is never started twice.
 */
export class TurnRunner {
  private readonly running = new Map<string, RunningTurn>();
  private readonly finished = new Set<Promise<void>>();

  constructor(private readonly dependencies: TurnRunnerDependencies) {}

  handleTurnStart(message: ServerMessageOfType<"turn.start">): void {
    const turn = message.payload;
    const { journal, outbound } = this.dependencies;
    const known = journal.find(turn.turn_id);
    if (known !== undefined) {
      outbound.send(buildConnectorMessage("turn.status", { turn_id: turn.turn_id, state: known.state }, message.message_id));
      return;
    }
    const admission = admitTurn(turn, {
      configuration: this.dependencies.configuration,
      sessions: this.dependencies.sessions,
      agentIsReady: this.dependencies.agentIsReady,
      runningTurnCount: this.running.size,
      agentProcessCount: this.dependencies.agentProcessCount(),
    });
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
          },
          message.message_id,
        ),
      );
      return;
    }
    journal.recordAccepted({
      turnId: turn.turn_id,
      attempt: turn.attempt,
      threadId: turn.thread_id,
      sessionKey: turn.agent_session.key,
      sessionMode: turn.agent_session.mode,
      routeName: turn.route.kind === "agent" ? turn.route.agent_id : turn.route.route_id,
      startMessageId: message.message_id,
    });
    outbound.send(buildConnectorMessage("turn.accepted", { turn_id: turn.turn_id, attempt: turn.attempt }, message.message_id));
    const execution = this.execute(turn, message.message_id);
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
    await this.dependencies.sessions.close(message.payload.session_key);
    this.dependencies.outbound.send(
      buildConnectorMessage("agent_session.closed", { session_key: message.payload.session_key, reason: "closed_by_server" }, message.message_id),
    );
  }

  /** A session the connector lost by itself (adapter exit). */
  reportSessionClosed(sessionKey: string, reason: AgentSessionClosedReason): void {
    this.dependencies.outbound.send(buildConnectorMessage("agent_session.closed", { session_key: sessionKey, reason }));
  }

  /** Every journaled, unacknowledged result again (on reconnect, and periodically). */
  resendPendingResults(): void {
    for (const result of this.dependencies.journal.pendingResults()) {
      this.dependencies.outbound.send(buildConnectorMessage("turn.finished", result));
    }
  }

  runningTurns(): { turn_id: string; state: RunningTurnState }[] {
    return [...this.running.values()].map((running) => ({ turn_id: running.turn.turn_id, state: running.state }));
  }

  freeTurnSlots(): number {
    return Math.max(0, this.dependencies.configuration.limits.maximum_concurrent_turns - this.running.size);
  }

  /** Stops every running turn and waits until each has journaled its result. */
  async stopAll(): Promise<void> {
    for (const running of this.running.values()) running.stop.abort("cancel" satisfies TurnStopReason);
    await Promise.all([...this.finished]);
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
      await route.run({
        turn,
        startMessageId,
        result,
        stopSignal: running.stop.signal,
        events: {
          progress: (event) => { progress.add(event); },
          beforeProviderContact: () => {
            journal.markProviderContactPossible(turn.turn_id);
            if (running.state === "accepted") running.state = "running";
            return Promise.resolve();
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
      result.conclude({ outcome: "failed", problem: createProblem("internal_error", "The connector failed while running the turn.", startMessageId) });
    } finally {
      clearTimeout(timeout);
      progress.flush();
      progress.close();
    }
    if (!result.isConcluded) {
      result.conclude({ outcome: "failed", problem: createProblem("internal_error", "The route ended without a result.", startMessageId) });
    }
    const finished = result.build();
    journal.recordResult(turn.turn_id, finished);
    this.running.delete(turn.turn_id);
    logger.log("info", "turn_finished", { turn_id: turn.turn_id, outcome: finished.outcome, provider_contact: finished.provider_contact });
    this.dependencies.outbound.send(buildConnectorMessage("turn.finished", finished));
  }
}

/**
 * The result of a turn that was accepted but not finished when the connector stopped
 * (CN-12): its agent process died with the connector. A turn journaled as `accepted`
 * never reached a provider; any later state may have (Q-53 proposes reporting `none`
 * for the first, as done here).
 */
export function interruptedTurnResult(record: JournalTurnRecord, now: Date = new Date()): TurnFinished {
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
    session_use: record.session_mode === "continue" ? "continued" : record.session_mode,
    agent_compacted_context: false,
    provider_contact: record.state === "accepted" ? "none" : record.provider_contact === "none" ? "possible" : record.provider_contact,
    problem: createProblem("turn_interrupted", "The connector stopped during the turn.", record.start_message_id),
    started_at: record.accepted_at,
    finished_at: finishedAt,
  };
}
