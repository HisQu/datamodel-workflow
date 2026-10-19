import type { ThreadEntry } from "../../../api/threads/liveMessages";

/**
 * The newest entry of the held log that records a step of the Thread's Workflow: its turn
 * or tool turn request, a human step request or a Workflow event. The Workflow graph links each step to
 * it (P-14 "clicking opens the entry"). `null` while the step has no entry among those held.
 */
export function latestEntryOfStep(entries: readonly ThreadEntry[], stepKey: string): number | null {
  for (let index = entries.length - 1; index >= 0; index -= 1) {
    const entry = entries[index];
    if (entry !== undefined && stepKeyOf(entry) === stepKey) {
      return entry.number;
    }
  }
  return null;
}

function stepKeyOf(entry: ThreadEntry): string | null {
  const payload = entry.payload;
  const recordsStep =
    payload.kind === "turn_requested" ||
    payload.kind === "tool_turn_requested" ||
    payload.kind === "human_step_requested" ||
    payload.kind === "workflow_event";
  return recordsStep ? payload.step_key : null;
}
