import type { AgentSessionMode, ProviderContact, ToolRunRuntimeIdentity, TurnFinishedPayload } from "../protocol/messages.js";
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

/** What every journaled turn records, agent or tool. */
interface JournalTurnCommon {
  readonly turn_id: string;
  readonly attempt: number;
  readonly thread_id: string;
  /** The agent ID, API route ID or tool runtime, for a result written after a restart. */
  readonly route_name: string;
  /** The `turn.start` message, which problems about this turn name. */
  readonly start_message_id: string;
  readonly state: JournalTurnState;
  readonly accepted_at: string;
  readonly updated_at: string;
  /** What is known about provider contact so far; never lowered. */
  readonly provider_contact: ProviderContact;
  /** Held from `finishing` until acknowledged; no prompts or outputs beyond this result. */
  readonly result: TurnFinishedPayload | null;
}

export interface AgentJournalTurnRecord extends JournalTurnCommon {
  readonly turn_kind: "agent";
  readonly session_key: string;
  readonly session_mode: AgentSessionMode;
  /** The agent's own ID of the session (ACP), once it is open; kept while the record is (E-2). */
  readonly agent_session_id?: string;
}

/** A tool turn (processes.md P-1): the same journal and at-most-once rule as an agent turn. */
export interface ToolJournalTurnRecord extends JournalTurnCommon {
  readonly turn_kind: "tool";
  /** Echoed in an interrupted turn's result. */
  readonly run_digest: string;
  readonly runtime: ToolRunRuntimeIdentity;
}

export type JournalTurnRecord = AgentJournalTurnRecord | ToolJournalTurnRecord;

/** The fields every record shares; what a state change may replace. */
export type JournalTurnChanges = Partial<Pick<JournalTurnCommon, "state" | "updated_at" | "provider_contact" | "result">>;

export interface JournalDocument {
  readonly format: "dmw-connector-journal/1";
  readonly turns: readonly JournalTurnRecord[];
}

interface AcceptedTurnCommon {
  readonly turnId: string;
  readonly attempt: number;
  readonly threadId: string;
  readonly routeName: string;
  readonly startMessageId: string;
}

export type AcceptedTurn =
  | (AcceptedTurnCommon & { readonly turnKind: "agent"; readonly sessionKey: string; readonly sessionMode: AgentSessionMode })
  | (AcceptedTurnCommon & { readonly turnKind: "tool"; readonly runDigest: string; readonly runtime: ToolRunRuntimeIdentity });

/**
 * A record as read from disk. Journals written before tool turns name no `turn_kind`;
 * every turn in them was an agent turn.
 */
export function readJournalRecord(stored: JournalTurnRecord | Omit<AgentJournalTurnRecord, "turn_kind">): JournalTurnRecord {
  return "turn_kind" in stored ? stored : { ...stored, turn_kind: "agent" };
}
