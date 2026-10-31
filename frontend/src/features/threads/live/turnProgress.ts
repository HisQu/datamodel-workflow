import type { PlanEntry, ToolCallSnapshot, TurnProgressMessage, TurnSnapshotMessage } from "../../../api/threads/liveMessages";

/**
 * What a running turn has done so far (threads.md T-15): the agent's text, its tool calls
 * and its plan, or a tool's count of its work (F67) and the model fetched before it (V-4). Ephemeral: the server keeps it in memory only and the result is the
 * `turn_finished` entry, which replaces it. Updates carry a sequence number; an older or
 * repeated one changes nothing.
 */
export interface TurnProgressView {
  readonly turnId: string;
  readonly sequence: number;
  readonly messages: readonly string[];
  readonly toolCalls: readonly ToolCallSnapshot[];
  readonly plan: readonly PlanEntry[];
  /** A tool's latest count of its work, such as documents converted of all. */
  readonly work: WorkProgress | null;
  /** The bytes of the local model being fetched for a tool's run, before it starts (V-4); `null` once it is there. */
  readonly modelBytes: number | null;
}

export interface WorkProgress {
  readonly done: number;
  readonly total: number;
}

export function applyTurnSnapshot(current: TurnProgressView | null, snapshot: TurnSnapshotMessage): TurnProgressView | null {
  if (current !== null && current.turnId === snapshot.turn_id && current.sequence >= snapshot.progress_sequence) {
    return current;
  }
  return {
    turnId: snapshot.turn_id,
    sequence: snapshot.progress_sequence,
    messages: snapshot.messages,
    toolCalls: snapshot.tool_calls,
    plan: current?.turnId === snapshot.turn_id ? current.plan : [],
    work: snapshot.work === undefined || snapshot.work === null ? null : { done: snapshot.work.done, total: snapshot.work.total },
    modelBytes: snapshot.model_download == null || snapshot.model_download.finished ? null : snapshot.model_download.received_bytes,
  };
}

export function applyTurnProgress(current: TurnProgressView | null, progress: TurnProgressMessage): TurnProgressView {
  const base: TurnProgressView =
    current?.turnId === progress.turn_id ? current : { turnId: progress.turn_id, sequence: 0, messages: [], toolCalls: [], plan: [], work: null, modelBytes: null };
  if (progress.progress_sequence <= base.sequence) {
    return base;
  }
  let messages = [...base.messages];
  let toolCalls = [...base.toolCalls];
  let plan = base.plan;
  let work = base.work;
  let modelBytes = base.modelBytes;
  for (const event of progress.events) {
    switch (event.kind) {
      case "message_delta": {
        while (messages.length <= event.message_index) {
          messages.push("");
        }
        messages = messages.map((text, index) => (index === event.message_index ? text + event.text : text));
        break;
      }
      case "tool_call": {
        const snapshot: ToolCallSnapshot = {
          tool_call_id: event.tool_call_id,
          title: event.title,
          tool_kind: event.tool_kind,
          status: event.status,
        };
        const known = toolCalls.some((call) => call.tool_call_id === event.tool_call_id);
        toolCalls = known ? toolCalls.map((call) => (call.tool_call_id === event.tool_call_id ? snapshot : call)) : [...toolCalls, snapshot];
        break;
      }
      case "plan":
        plan = event.entries;
        break;
      case "work_progress":
        work = { done: event.done, total: event.total };
        break;
      case "model_download":
        modelBytes = event.finished ? null : event.received_bytes;
        break;
    }
  }
  return { turnId: base.turnId, sequence: progress.progress_sequence, messages, toolCalls, plan, work, modelBytes };
}
