import type { OpenTurnView } from "../page/threadPageContext";

/**
 * How the open turn is worded: by its state, and while it runs by who runs it, as the server
 * states it (`executor`). No agent works on a tool step (F67).
 */
export function turnActivityKey(turn: Pick<OpenTurnView, "executor" | "state">): string {
  const state = turn.state ?? "queued";
  return state === "running" && turn.executor === "tool" ? "threads.turnActivity.toolRunning" : `threads.turnStates.${state}`;
}
