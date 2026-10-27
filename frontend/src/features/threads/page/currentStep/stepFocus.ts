import type { WorkflowStepStart } from "../../../../api/content/processDefinitions";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";

/**
 * What the current step shows (F33, R-4). These are presentation states read from the
 * runner's progress (T-7); they are no second Workflow state machine. "Due" only means the
 * sequence reached a step, so it is never shown: a due step is Ready, or Needs input when a
 * required input has nothing to fill it.
 */
export type CurrentStepState = "needsInput" | "ready" | "waitingForYou" | "running" | "failed";

/**
 * The states the current step names in a chip (F56). Ready says itself by Run, and Needs
 * input by its question, so neither competes with the Thread's "Input" (F54).
 */
export const LABELLED_STEP_STATES = ["waitingForYou", "running", "failed"] as const satisfies readonly CurrentStepState[];
export type LabelledStepState = (typeof LABELLED_STEP_STATES)[number];

export interface CurrentStep {
  readonly stepKey: string;
  /** 1-based, in the Workflow's order. */
  readonly position: number;
  readonly state: CurrentStepState;
}

export interface UpcomingStep {
  readonly stepKey: string;
  /** How it starts once reached (W-7); `null` while the Workflow is unread. */
  readonly start: WorkflowStepStart | null;
}

export interface StepFocus {
  /** `null` when no step is current: the Workflow is done, left, or not reached any step. */
  readonly current: CurrentStep | null;
  /** The steps after the current one that have not settled, in order. */
  readonly upcoming: readonly UpcomingStep[];
  readonly total: number;
}

export interface StepFocusFacts {
  /** The runner's progress, in the Workflow's order. */
  readonly progress: Readonly<Record<string, StepProgressState>>;
  /** The step of the open turn, if a step runs now. */
  readonly runningStep: string | null;
  /** The step of the person step that waits for an answer, if one does. */
  readonly waitingStep: string | null;
  /** Whether a step lacks a required input; read from its declarations. */
  readonly lacksInput: (stepKey: string) => boolean;
  readonly startOf: (stepKey: string) => WorkflowStepStart | null;
}

const SETTLED: ReadonlySet<StepProgressState> = new Set<StepProgressState>(["done", "skipped"]);

/**
 * The step the Thread is at: the one running, else the one waiting for a person, else the
 * first failed one, else the first due one. Pure, so each state is tested in one place.
 */
export function stepFocus(facts: StepFocusFacts): StepFocus {
  const order = Object.keys(facts.progress);
  const stateOf = (stepKey: string) => facts.progress[stepKey];
  const pick = (stepKey: string | null, state: CurrentStepState): CurrentStep | null =>
    stepKey === null || !order.includes(stepKey) ? null : { stepKey, position: order.indexOf(stepKey) + 1, state };
  const firstWith = (wanted: StepProgressState) => order.find((stepKey) => stateOf(stepKey) === wanted) ?? null;
  const due = firstWith("due");

  const current =
    pick(facts.runningStep, "running") ??
    pick(facts.waitingStep, "waitingForYou") ??
    pick(firstWith("failed"), "failed") ??
    pick(due, due !== null && facts.lacksInput(due) ? "needsInput" : "ready");
  const after = current === null ? order.length : current.position;
  const upcoming = order
    .slice(after)
    .filter((stepKey) => { const state = stateOf(stepKey); return state !== undefined && !SETTLED.has(state); })
    .map((stepKey) => ({ stepKey, start: facts.startOf(stepKey) }));
  return { current, upcoming, total: order.length };
}

/**
 * The current step as its changed values leave it (ADR-0032 D7): while values are changed,
 * a Ready or Needs input step is what module B's plan for those values says, Ready only with
 * no reason left; `pending` while that answer has not come, so Run waits for it.
 */
export function withDraft(current: CurrentStep | null, drafting: boolean, draftReasons: number | null): { readonly current: CurrentStep | null; readonly pending: boolean } {
  if (current === null || !drafting || (current.state !== "ready" && current.state !== "needsInput")) {
    return { current, pending: false };
  }
  if (draftReasons === null) return { current, pending: true };
  return { current: { ...current, state: draftReasons === 0 ? "ready" : "needsInput" }, pending: false };
}
