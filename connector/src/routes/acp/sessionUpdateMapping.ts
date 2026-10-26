import type { SessionUpdate, ToolCall, ToolCallUpdate, UsageUpdate } from "@agentclientprotocol/sdk";

import type { ProgressEvent, UsageCost } from "../../protocol/messages.js";
import type { TurnResultBuilder } from "../turnResultBuilder.js";
import type { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";

/** Per-turn state the mapping keeps between updates. */
export interface UpdateMappingState {
  /** Messages without a `messageId` are split where other updates come between them. */
  messageSegment: number;
  lastUpdateWasMessage: boolean;
  /** The agent's latest cumulative cost seen in this turn. */
  latestCumulativeCost: UsageCost | null;
  /**
   * The context window size of the turn's latest `usage_update`. Only the last of a
   * completed turn is kept as a fact: an adapter may send an estimate until the provider's
   * answer states the window (claude-agent-acp does).
   */
  latestContextWindowTokens: number | null;
}

export function newUpdateMappingState(): UpdateMappingState {
  return { messageSegment: 0, lastUpdateWasMessage: false, latestCumulativeCost: null, latestContextWindowTokens: null };
}

export interface UpdateMappingContext {
  readonly result: TurnResultBuilder;
  readonly workspace: WorkspaceBoundary;
  readonly state: UpdateMappingState;
  readonly emitProgress: (event: ProgressEvent) => void;
  readonly providerOutputArrived: () => void;
}

/**
 * Maps one ACP `session/update` to the turn result and to lossy progress (connector.md
 * CN-5 step 6). Thoughts are dropped: not shown, not recorded.
 */
export function applySessionUpdate(update: SessionUpdate, context: UpdateMappingContext): void {
  const { result, state } = context;
  const isMessage = update.sessionUpdate === "agent_message_chunk";
  if (!isMessage && state.lastUpdateWasMessage) state.messageSegment += 1;
  state.lastUpdateWasMessage = isMessage;

  switch (update.sessionUpdate) {
    case "agent_message_chunk": {
      context.providerOutputArrived();
      if (update.content.type !== "text") return;
      const messageKey = update.messageId ?? `segment-${state.messageSegment}`;
      const messageIndex = result.appendMessageText(messageKey, update.content.text);
      context.emitProgress({ kind: "message_delta", message_index: messageIndex, text: update.content.text });
      return;
    }
    case "agent_thought_chunk":
      context.providerOutputArrived();
      return;
    case "tool_call":
    case "tool_call_update": {
      context.providerOutputArrived();
      const merged = result.observeToolCall(toolCallObservation(update, context.workspace));
      context.emitProgress({
        kind: "tool_call",
        tool_call_id: merged.tool_call_id,
        title: merged.title,
        tool_kind: merged.tool_kind,
        status: merged.status,
      });
      return;
    }
    case "plan":
      context.emitProgress({
        kind: "plan",
        entries: update.entries.map((entry) => ({ content: entry.content, priority: entry.priority, status: entry.status })),
      });
      return;
    case "usage_update":
      state.latestCumulativeCost = costOf(update) ?? state.latestCumulativeCost;
      state.latestContextWindowTokens = Number.isSafeInteger(update.size) && update.size > 0 ? update.size : state.latestContextWindowTokens;
      return;
    case "compaction_update":
      result.markContextCompacted();
      return;
    default:
      return;
  }
}

export function toolCallObservation(toolCall: ToolCall | ToolCallUpdate, workspace: WorkspaceBoundary) {
  return {
    toolCallId: toolCall.toolCallId,
    title: toolCall.title,
    toolKind: toolCall.kind,
    status: toolCall.status,
    locations: toolCall.locations?.map((location) => workspace.reportableLocation(location.path)),
  };
}

function costOf(update: UsageUpdate): UsageCost | null {
  return update.cost === undefined || update.cost === null ? null : { amount: update.cost.amount, currency: update.cost.currency };
}

/** The turn's cost from cumulative costs before and after it, when both are known. */
export function costDifference(before: UsageCost | null, after: UsageCost | null): UsageCost | null {
  if (before === null || after === null || before.currency !== after.currency) return null;
  return { amount: Math.max(0, after.amount - before.amount), currency: after.currency };
}
