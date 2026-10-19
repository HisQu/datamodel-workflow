import type { AgentSessionMode, ProviderContact, TurnFinished } from "../protocol/messages.js";
import { StateMachine } from "../stateMachine/stateMachine.js";

/**
 * The durable states of an accepted turn (connector.md "States and lifecycle"). `received`
 * and `rejected` are never journaled: a rejected turn contacted nothing.
 *
 * - accepted: journaled and `turn.accepted` sent; no provider contacted yet.
 * - running: journaled immediately before the first provider contact (prompt or request).
 * - cancelling: `turn.cancel` arrived while running.
 * - finishing: the result is journaled and waits for `turn.finished.ack`.
 * - delivered: acknowledged; only the ID is kept, so the turn is never started again.
 */
export type JournalTurnState = "accepted" | "running" | "cancelling" | "finishing" | "delivered";

export const journalTurnStateMachine = new StateMachine<JournalTurnState>("journal turn", {
  accepted: ["running", "cancelling", "finishing"],
  running: ["cancelling", "finishing"],
  cancelling: ["finishing"],
  finishing: ["delivered"],
  delivered: [],
});

export interface JournalTurnRecord {
  readonly turn_id: string;
  readonly attempt: number;
  readonly thread_id: string;
  readonly session_key: string;
  readonly session_mode: AgentSessionMode;
  /** The agent ID or API route ID, for a result written after a restart. */
  readonly route_name: string;
  /** The `turn.start` message, which problems about this turn name. */
  readonly start_message_id: string;
  readonly state: JournalTurnState;
  readonly accepted_at: string;
  readonly updated_at: string;
  /** What is known about provider contact so far; never lowered. */
  readonly provider_contact: ProviderContact;
  /** Held from `finishing` until acknowledged; no prompts or outputs beyond this result. */
  readonly result: TurnFinished | null;
}

export interface JournalDocument {
  readonly format: "dmw-connector-journal/1";
  readonly turns: readonly JournalTurnRecord[];
}

export interface AcceptedTurn {
  readonly turnId: string;
  readonly attempt: number;
  readonly threadId: string;
  readonly sessionKey: string;
  readonly sessionMode: AgentSessionMode;
  readonly routeName: string;
  readonly startMessageId: string;
}
