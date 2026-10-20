import type { StepOutputPayload, ThreadEntry, ToolTurnFinishedPayload, ToolTurnRequestedPayload } from "../../../api/threads/liveMessages";

/**
 * The log as the reader sees it (design review item 3): one block per tool step instead of
 * its request, each output and its result. Entries stay in log order (threads.md T-1): a
 * step's entries form one block only while nothing else comes between them. Pure, so the
 * grouping is tested in one place.
 */

/** A tool step's entries, from its request; outputs and result as they arrive. */
export interface ToolStepBlock {
  readonly kind: "toolStep";
  readonly turnId: string;
  readonly request: ThreadEntry & { readonly payload: ToolTurnRequestedPayload };
  readonly outputs: readonly (ThreadEntry & { readonly payload: StepOutputPayload })[];
  /** `null` while the step runs. */
  readonly finished: (ThreadEntry & { readonly payload: ToolTurnFinishedPayload }) | null;
}

export type LogBlock = { readonly kind: "entry"; readonly entry: ThreadEntry } | ToolStepBlock;

/** The step a turn ran, from its request, so its outputs can be named. */
export interface TurnStep {
  readonly stepKey: string | null;
  readonly step: string | null;
}

export interface LogView {
  readonly blocks: readonly LogBlock[];
  readonly turnSteps: ReadonlyMap<string, TurnStep>;
}

export function logView(entries: readonly ThreadEntry[]): LogView {
  const blocks: LogBlock[] = [];
  const turnSteps = new Map<string, TurnStep>();
  for (const entry of entries) {
    const payload = entry.payload;
    if ((payload.kind === "turn_requested" || payload.kind === "tool_turn_requested") && payload.step_key !== null) {
      turnSteps.set(payload.turn_id, { stepKey: payload.step_key, step: payload.step });
    }
    const last = blocks.at(-1);
    const open = last?.kind === "toolStep" && last.finished === null ? last : null;
    if (payload.kind === "tool_turn_requested") {
      blocks.push({ kind: "toolStep", turnId: payload.turn_id, request: { ...entry, payload }, outputs: [], finished: null });
    } else if (open !== null && payload.kind === "step_output" && payload.turn_id === open.turnId) {
      blocks[blocks.length - 1] = { ...open, outputs: [...open.outputs, { ...entry, payload }] };
    } else if (open !== null && payload.kind === "tool_turn_finished" && payload.turn_id === open.turnId) {
      blocks[blocks.length - 1] = { ...open, finished: { ...entry, payload } };
    } else {
      blocks.push({ kind: "entry", entry });
    }
  }
  return { blocks, turnSteps };
}

/** Every entry of a block, in log order. */
export function entriesOfBlock(block: ToolStepBlock): readonly ThreadEntry[] {
  return [block.request, ...block.outputs, ...(block.finished === null ? [] : [block.finished])];
}
