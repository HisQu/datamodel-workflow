import type { ProgressEvent, TurnStart } from "../protocol/messages.js";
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
