import { protocolTimestamp } from "../protocol/identifiers.js";
import { higherProviderContact } from "../protocol/messages.js";
import type {
  AgentSetupRecord,
  LocalToolCall,
  Problem,
  ProviderContact,
  AgentSessionMode,
  SessionUse,
  StopReason,
  ToolCallStatus,
  ToolKind,
  TurnFinished,
  TurnStart,
  UsageCost,
  UsageRecord,
  UsageTotals,
} from "../protocol/messages.js";

export type TurnConclusion =
  | { readonly outcome: "completed"; readonly stopReason: Exclude<StopReason, "cancelled"> }
  | { readonly outcome: "cancelled" }
  | { readonly outcome: "failed"; readonly problem: Problem };

export interface ToolCallObservation {
  readonly toolCallId: string;
  readonly title?: string | null | undefined;
  readonly toolKind?: ToolKind | null | undefined;
  readonly status?: ToolCallStatus | null | undefined;
  /** Already workspace-relative, or `<outside workspace>`. */
  readonly locations?: readonly string[] | undefined;
}

/**
 * Collects what happened in one turn, whichever route ran it, and produces the
 * `turn.finished` payload (connector.md CN-5 "The result holds …").
 */
/** How a turn used its agent session, as the server asked for it. */
export function sessionUseOf(mode: AgentSessionMode): SessionUse {
  switch (mode) {
    case "continue":
      return "continued";
    case "resume":
      return "resumed";
    case "fresh":
    case "isolated":
      return mode;
  }
}

export class TurnResultBuilder {
  private readonly messages: string[] = [];
  private readonly messageIndexByKey = new Map<string, number>();
  private readonly toolCalls = new Map<string, LocalToolCall>();
  private readonly usageRecords: UsageRecord[] = [];
  private agent: TurnFinished["agent"] = { name: "unknown", version: null, model_id: null };
  private agentSetup: AgentSetupRecord | null = null;
  private sessionUse: SessionUse;
  private compacted = false;
  private contact: ProviderContact = "none";
  private conclusion: TurnConclusion | null = null;
  private readonly startedAt: string;

  constructor(
    private readonly turn: Pick<TurnStart, "turn_id" | "attempt" | "agent_session">,
    now: Date = new Date(),
  ) {
    this.startedAt = protocolTimestamp(now);
    this.sessionUse = sessionUseOf(turn.agent_session.mode);
  }

  /** Appends text to the message with this key (a new key starts a new message). */
  appendMessageText(messageKey: string, text: string): number {
    let index = this.messageIndexByKey.get(messageKey);
    if (index === undefined) {
      index = this.messages.length;
      this.messageIndexByKey.set(messageKey, index);
      this.messages.push("");
    }
    this.messages[index] = `${this.messages[index] ?? ""}${text}`;
    return index;
  }

  /** Merges an observation into the tool call with that ID; returns the merged call. */
  observeToolCall(observation: ToolCallObservation): LocalToolCall {
    const previous = this.toolCalls.get(observation.toolCallId);
    const merged: LocalToolCall = {
      tool_call_id: observation.toolCallId,
      title: observation.title ?? previous?.title ?? "",
      tool_kind: observation.toolKind ?? previous?.tool_kind ?? "other",
      status: observation.status ?? previous?.status ?? "pending",
      locations: observation.locations !== undefined ? [...observation.locations] : (previous?.locations ?? []),
    };
    this.toolCalls.set(observation.toolCallId, merged);
    return merged;
  }

  addUsageRecord(record: UsageRecord): void {
    this.usageRecords.push(record);
  }

  setAgent(agent: TurnFinished["agent"]): void {
    this.agent = agent;
  }

  /** Agent turns: the setup the session runs with (agent-profiles.md AP-3). */
  setAgentSetup(setup: AgentSetupRecord): void {
    this.agentSetup = setup;
  }

  get agentRan(): TurnFinished["agent"] {
    return this.agent;
  }

  setSessionUse(sessionUse: SessionUse): void {
    this.sessionUse = sessionUse;
  }

  markContextCompacted(): void {
    this.compacted = true;
  }

  /** Raises what is known about provider contact; it is never lowered. */
  raiseProviderContact(contact: ProviderContact): void {
    this.contact = higherProviderContact(this.contact, contact);
  }

  get providerContact(): ProviderContact {
    return this.contact;
  }

  /** The first conclusion wins: a crash after a cancel is still a cancel. */
  conclude(conclusion: TurnConclusion): void {
    this.conclusion ??= conclusion;
  }

  get isConcluded(): boolean {
    return this.conclusion !== null;
  }

  build(finishedAt: Date = new Date()): TurnFinished {
    const conclusion = this.conclusion;
    if (conclusion === null) throw new Error("A turn result needs a conclusion before it is built.");
    return {
      turn_id: this.turn.turn_id,
      attempt: this.turn.attempt,
      outcome: conclusion.outcome,
      stop_reason: conclusion.outcome === "completed" ? conclusion.stopReason : conclusion.outcome === "cancelled" ? "cancelled" : null,
      agent_messages: this.messages.filter((message) => message !== ""),
      local_tool_calls: [...this.toolCalls.values()],
      usage: { records: [...this.usageRecords], total: totalUsage(this.usageRecords) },
      agent: this.agent,
      session_use: this.sessionUse,
      agent_compacted_context: this.compacted,
      provider_contact: this.contact,
      problem: conclusion.outcome === "failed" ? conclusion.problem : null,
      started_at: this.startedAt,
      finished_at: protocolTimestamp(finishedAt),
      ...(this.agentSetup === null ? {} : { agent_setup: this.agentSetup }),
    };
  }
}

/**
 * A total only when every record knows the value: unknown usage is never 0 (Q-50, threads.md
 * T-12), so one unknown record makes the total unknown; the records keep what they know. The
 * rule is module C's; `schema/usage-totals/golden.json` pins it for this adapter and the server's.
 */
export function totalUsage(records: readonly UsageRecord[]): UsageTotals {
  return {
    input_tokens: sumOfAll(records.map((record) => record.input_tokens)),
    output_tokens: sumOfAll(records.map((record) => record.output_tokens)),
    cached_input_tokens: sumOfAll(records.map((record) => record.cached_input_tokens)),
    cache_write_input_tokens: sumOfAll(records.map((record) => record.cache_write_input_tokens ?? null)),
    reasoning_tokens: sumOfAll(records.map((record) => record.reasoning_tokens)),
    cost: costOfAll(records.map((record) => record.cost)),
  };
}

function sumOfAll(values: readonly (number | null)[]): number | null {
  const known = values.filter((value): value is number => value !== null);
  return known.length === 0 || known.length < values.length ? null : known.reduce((sum, value) => sum + value, 0);
}

/** Every record's cost, in one currency; otherwise unknown. */
function costOfAll(costs: readonly (UsageCost | null)[]): UsageCost | null {
  const known = costs.filter((cost): cost is UsageCost => cost !== null);
  const first = known[0];
  if (first === undefined || known.length < costs.length || known.some((cost) => cost.currency !== first.currency)) return null;
  return { amount: known.reduce((sum, cost) => sum + cost.amount, 0), currency: first.currency };
}
