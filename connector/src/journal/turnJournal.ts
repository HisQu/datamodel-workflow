import { readJsonFile, writeJsonFileAtomically } from "../storage/atomicJsonFile.js";
import { higherProviderContact, type TurnFinishedPayload } from "../protocol/messages.js";
import {
  journalTurnStateMachine,
  type AcceptedTurn,
  readJournalRecord,
  type JournalDocument,
  type JournalTurnChanges,
  type JournalTurnRecord,
  type JournalTurnState,
} from "./journalTypes.js";

/** Where a session key's conversation lives on this PC (E-2). */
export interface JournaledAgentSession {
  readonly agentId: string;
  readonly agentSessionId: string;
}

export class TurnAlreadyJournaledError extends Error {
  constructor(readonly turnId: string) {
    super(`Turn ${turnId} is already in the journal; a turn is accepted at most once.`);
  }
}

export class UnknownJournalTurnError extends Error {
  constructor(readonly turnId: string) {
    super(`Turn ${turnId} is not in the journal.`);
  }
}

const millisecondsPerDay = 86_400_000;

/**
 * The connector's durable record of accepted turns and undelivered results (connector.md
 * CN-12, threads.md T-11), agent and tool turns alike. Every change is written to disk,
 * atomically, before the method returns; so a turn is journaled before `turn.accepted` is
 * sent and marked `running` before any provider is contacted or any tool process starts.
 */
export class TurnJournal {
  private records = new Map<string, JournalTurnRecord>();
  /**
   * Turns not yet delivered when this connector started: an earlier run, perhaps an older
   * version, journaled their result, or what an interrupted result is built from on recovery.
   * Known only in memory; the stored shape is unchanged.
   */
  private readonly earlierRunResults = new Set<string>();

  private constructor(
    private readonly filePath: string,
    private readonly now: () => Date,
  ) {}

  static open(filePath: string, now: () => Date = () => new Date()): TurnJournal {
    const journal = new TurnJournal(filePath, now);
    const document = readJsonFile(filePath) as JournalDocument | undefined;
    for (const stored of document?.turns ?? []) {
      const record = readJournalRecord(stored);
      journal.records.set(record.turn_id, record);
      if (record.state !== "delivered") journal.earlierRunResults.add(record.turn_id);
    }
    return journal;
  }

  /** Whether the turn's pending result rests on what was journaled before this connector started. */
  isEarlierRunResult(turnId: string): boolean {
    return this.earlierRunResults.has(turnId);
  }

  find(turnId: string): JournalTurnRecord | undefined {
    return this.records.get(turnId);
  }

  /** Accepts a turn at most once, ever: a known ID throws, whatever its attempt. */
  recordAccepted(turn: AcceptedTurn): JournalTurnRecord {
    if (this.records.has(turn.turnId)) throw new TurnAlreadyJournaledError(turn.turnId);
    const at = this.timestamp();
    const common = {
      turn_id: turn.turnId,
      attempt: turn.attempt,
      thread_id: turn.threadId,
      route_name: turn.routeName,
      start_message_id: turn.startMessageId,
      state: "accepted",
      accepted_at: at,
      updated_at: at,
      provider_contact: "none",
      result: null,
    } as const;
    const record: JournalTurnRecord =
      turn.turnKind === "agent"
        ? { ...common, turn_kind: "agent", session_key: turn.sessionKey, session_mode: turn.sessionMode }
        : { ...common, turn_kind: "tool", run_digest: turn.runDigest, runtime: turn.runtime };
    const candidate = new Map(this.records);
    candidate.set(turn.turnId, record);
    this.persist(candidate);
    return record;
  }

  /**
   * Call immediately before the turn's work leaves the connector: the first prompt or
   * request to a provider, or the start of a tool process. From here on a restart reports
   * the turn interrupted instead of never started.
   */
  markRunning(turnId: string): void {
    const record = this.require(turnId);
    if (record.state !== "accepted") return;
    this.replace(record, { state: journalTurnStateMachine.assertTransition("accepted", "running") });
  }

  /** Call immediately before the first prompt or request goes to a provider. */
  markProviderContactPossible(turnId: string): void {
    const record = this.require(turnId);
    const state = record.state === "accepted" ? journalTurnStateMachine.assertTransition("accepted", "running") : record.state;
    this.replace(record, { state, provider_contact: higherProviderContact(record.provider_contact, "possible") });
  }

  markProviderContactConfirmed(turnId: string): void {
    const record = this.require(turnId);
    if (record.provider_contact === "confirmed") return;
    this.replace(record, { provider_contact: "confirmed" });
  }

  /** The agent's own ID of the turn's session, so a later `resume` turn can reopen it (E-2). */
  recordAgentSession(turnId: string, agentSessionId: string): void {
    const record = this.require(turnId);
    if (record.turn_kind !== "agent" || record.agent_session_id === agentSessionId) return;
    const candidate = new Map(this.records);
    candidate.set(turnId, { ...record, agent_session_id: agentSessionId, updated_at: this.timestamp() });
    this.persist(candidate);
  }

  /** The agent and its own session ID a session key ran in, as journaled; `undefined` when this connector never opened it. */
  agentSessionOf(sessionKey: string): JournaledAgentSession | undefined {
    for (const record of this.records.values()) {
      if (record.turn_kind === "agent" && record.session_key === sessionKey && record.agent_session_id !== undefined) {
        return { agentId: record.route_name, agentSessionId: record.agent_session_id };
      }
    }
    return undefined;
  }

  markCancelling(turnId: string): void {
    const record = this.require(turnId);
    this.replace(record, { state: journalTurnStateMachine.assertTransition(record.state, "cancelling") });
  }

  recordResult(turnId: string, result: TurnFinishedPayload): void {
    const record = this.require(turnId);
    this.replace(record, {
      state: journalTurnStateMachine.assertTransition(record.state, "finishing"),
      provider_contact: higherProviderContact(record.provider_contact, result.provider_contact),
      result,
    });
  }

  /** `turn.finished.ack`: forget the result, remember the ID. Repeated acks are harmless. */
  markDelivered(turnId: string): void {
    const record = this.records.get(turnId);
    if (record === undefined || record.state === "delivered") return;
    this.replace(record, { state: journalTurnStateMachine.assertTransition(record.state, "delivered"), result: null });
  }

  pendingResults(): TurnFinishedPayload[] {
    return [...this.records.values()].flatMap((record) =>
      record.state === "finishing" && record.result !== null ? [record.result] : [],
    );
  }

  unfinishedTurns(): JournalTurnRecord[] {
    return [...this.records.values()].filter(
      (record) => record.state === "accepted" || record.state === "running" || record.state === "cancelling",
    );
  }

  /**
   * After a connector restart, every accepted but unfinished turn gets a result built by
   * `interruptedResult` (`turn_interrupted`); its agent process died with the connector.
   * Returns the turns recovered.
   */
  recoverInterruptedTurns(interruptedResult: (record: JournalTurnRecord) => TurnFinishedPayload): JournalTurnRecord[] {
    const interrupted = this.unfinishedTurns();
    const candidate = new Map(this.records);
    for (const record of interrupted) {
      const result = interruptedResult(record);
      candidate.set(record.turn_id, {
        ...record,
        state: journalTurnStateMachine.assertTransition(record.state, "finishing"),
        provider_contact: higherProviderContact(record.provider_contact, result.provider_contact),
        result,
        updated_at: this.timestamp(),
      });
    }
    if (interrupted.length > 0) this.persist(candidate);
    return interrupted;
  }

  /** Drops delivered IDs older than the retention period. */
  pruneDelivered(retentionDays: number): number {
    const cutoff = this.now().getTime() - retentionDays * millisecondsPerDay;
    let removed = 0;
    const candidate = new Map(this.records);
    for (const record of [...this.records.values()]) {
      if (record.state === "delivered" && Date.parse(record.updated_at) < cutoff) {
        candidate.delete(record.turn_id);
        removed += 1;
      }
    }
    if (removed > 0) this.persist(candidate);
    return removed;
  }

  stateOf(turnId: string): JournalTurnState | undefined {
    return this.records.get(turnId)?.state;
  }

  private require(turnId: string): JournalTurnRecord {
    const record = this.records.get(turnId);
    if (record === undefined) throw new UnknownJournalTurnError(turnId);
    return record;
  }

  private replace(record: JournalTurnRecord, changes: JournalTurnChanges): void {
    const candidate = new Map(this.records);
    candidate.set(record.turn_id, { ...record, ...changes, updated_at: this.timestamp() });
    this.persist(candidate);
  }

  private persist(candidate: Map<string, JournalTurnRecord>): void {
    const document: JournalDocument = { format: "dmw-connector-journal/1", turns: [...candidate.values()] };
    writeJsonFileAtomically(this.filePath, document);
    this.records = candidate;
  }

  private timestamp(): string {
    return this.now().toISOString();
  }
}
