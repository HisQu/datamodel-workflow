import type { ProgressEvent, TurnStart } from "../protocol/messages.js";
import { createProblem } from "../protocol/problems.js";
import { draftPromptText, type OpenedDraft } from "../workspaces/stepDrafts.js";
import type { TurnResultBuilder } from "./turnResultBuilder.js";

/** Why a running turn is being stopped (CN-11). */
export type TurnStopReason = "cancel" | "timeout";

/**
 * What a route reports while it runs a turn. `beforeProviderContact` journals the turn
 * as `running` and must be awaited before the first prompt or request leaves the PC
 * (threads.md T-11).
 */
export interface TurnEventSink {
  progress(event: ProgressEvent): void;
  beforeProviderContact(): Promise<void>;
  providerOutputArrived(): void;
  /** The agent's own ID of the session the turn runs in, journaled so a later turn can resume it (processes.md E-2). */
  agentSessionOpened(agentSessionId: string): void;
}

export interface TurnExecution {
  readonly turn: TurnStart;
  /** The `turn.start` message; problems about this turn name it as their `request_id`. */
  readonly startMessageId: string;
  readonly result: TurnResultBuilder;
  readonly events: TurnEventSink;
  /** Aborted with a `TurnStopReason` as its reason. */
  readonly stopSignal: AbortSignal;
  /** The step's draft file, for a step whose output is one (threads.md T-3b); `null` otherwise. */
  readonly draft: OpenedDraft | null;
}

/**
 * One way of running a turn: through an ACP agent, or with an API key. A route never
 * throws for a turn's failure; it concludes the result builder instead (NFR-5).
 */
export interface TurnRoute {
  run(execution: TurnExecution): Promise<void>;
}

export function stopReasonOf(signal: AbortSignal): TurnStopReason {
  return signal.reason === "timeout" ? "timeout" : "cancel";
}

/**
 * A turn that stopped before its answer: past its time limit it failed, naming the limit so the Run can say it and
 * what to do (CN-11); stopped by a person or the server, it was cancelled.
 */
export function concludeStopped(execution: TurnExecution): void {
  if (execution.stopSignal.aborted && stopReasonOf(execution.stopSignal) === "timeout") {
    const details = { timeout_seconds: execution.turn.limits.timeout_seconds };
    execution.result.conclude({ outcome: "failed", problem: createProblem("turn_timed_out", "The turn ran past its time limit.", execution.startMessageId, details) });
  } else {
    execution.result.conclude({ outcome: "cancelled" });
  }
}

/** The turn's input as the agent reads it, and the draft's block after it (T-3b): the connector names the draft's path, which stays on the PC. */
export function promptTexts(execution: TurnExecution): string[] {
  const texts = execution.turn.input.map((block) => block.text);
  return execution.draft === null ? texts : [...texts, draftPromptText(execution.draft)];
}
