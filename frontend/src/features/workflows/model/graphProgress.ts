import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { FLATTENED_KEY_SEPARATOR, type WorkflowGraph } from "./workflowGraph";

/**
 * A Thread's step progress (T-7 step machine) on the graph's nodes (P-14 "Thread
 * overlay"). A step node shows its own state; a sub-workflow shows the state of its inner
 * steps taken together, so a collapsed input still says whether it ran, runs or failed.
 */
export function graphProgress(graph: WorkflowGraph, progress: Readonly<Record<string, StepProgressState>>): ReadonlyMap<string, StepProgressState> {
  const states = new Map<string, StepProgressState>();
  const entries = Object.entries(progress);
  for (const node of graph.nodes) {
    if ((node.kind !== "step" && node.kind !== "sub_workflow") || node.progressKey === null) {
      continue;
    }
    if (node.kind === "step") {
      const state = progress[node.progressKey];
      if (state !== undefined) {
        states.set(node.id, state);
      }
      continue;
    }
    const innerPrefix = node.progressKey + FLATTENED_KEY_SEPARATOR;
    const inner = entries.filter(([key]) => key.startsWith(innerPrefix)).map(([, state]) => state);
    const combined = combinedState(inner);
    if (combined !== null) {
      states.set(node.id, combined);
    }
  }
  return states;
}

/** The state of several steps run as one: a failure or a running step shows first. */
export function combinedState(states: readonly StepProgressState[]): StepProgressState | null {
  if (states.length === 0) {
    return null;
  }
  const has = (state: StepProgressState) => states.includes(state);
  if (has("failed")) {
    return "failed";
  }
  if (has("in_progress")) {
    return "in_progress";
  }
  if (has("due")) {
    return "due";
  }
  if (states.every((state) => state === "skipped")) {
    return "skipped";
  }
  if (states.every((state) => state === "done" || state === "skipped")) {
    return "done";
  }
  return has("done") || has("skipped") ? "in_progress" : "not_due";
}
