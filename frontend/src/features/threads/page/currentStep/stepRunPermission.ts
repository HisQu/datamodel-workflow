import type { ThreadState } from "../../../../api/threads/threadDecoders";
import type { StepDefinitionKind } from "../../../workflows/graph/stepKind";

/**
 * Whether a step of this kind may run now, for whoever may write in the Thread: in a live
 * Thread; a person step needs no connector, so whoever may write asks its participants also
 * in a saved Thread, as the server allows (an "Edit an item" Thread has no connector). The
 * Run controls show it to the host. One rule for the current step and the step list's "Run
 * to here".
 */
export function mayRunStep(mayWrite: boolean, threadState: ThreadState, kind: StepDefinitionKind | null): boolean {
  return mayWrite && (threadState === "live" || kind === "human");
}
