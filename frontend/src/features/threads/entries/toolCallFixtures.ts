import type { ToolCallPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { entry } from "./logFixtures";

/** Fictional tool records for call grouping and line tests. */
export function toolCall(
  number: number,
  changes: Partial<ToolCallPayload> = {},
): ThreadEntry & { payload: ToolCallPayload } {
  const payload: ToolCallPayload = {
    kind: "tool_call",
    turn_id: "turn-1",
    tool: "fictional_tool",
    arguments: {},
    result_summary: {},
    outcome: "ok",
    references_read: [],
    started_at: "2026-10-20T09:04:00Z",
    duration_milliseconds: 200,
    ...changes,
  };
  return { ...entry(number, payload), payload };
}
