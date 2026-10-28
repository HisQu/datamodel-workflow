import type { WorkflowStepStart } from "../../../../api/content/processDefinitions";
import type { StepPlan } from "../../../../api/content/stepPlans";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import type { StepKind } from "../../../workflows/graph/stepKind";
import type { CurrentStep } from "../currentStep/stepFocus";

/**
 * How far the Workflow can run from the current step (Johannes, 28 Oct, F100): "Run all"
 * runs every step, a person's step asking its person on the way; "Run to here" runs to one
 * step once every step up to it has its inputs and no person's step lies before it, and
 * only to a step the run stops after: a step that starts by itself (W-7) follows its
 * predecessor, so the run stops only before a step that starts on request, asks a person,
 * or at the end. Both are offered while the current step is ready or already running, never
 * while it waits for an input or a person, or failed. Module
 * B's step plans say what lacks an input; this only reads them. Pure, so each rule is
 * tested in one place.
 */
export interface RunReach {
  /** The steps after the current one that "Run to here" may run to. */
  readonly runTo: ReadonlySet<string>;
  /** The last step, when "Run all" may run; `null` when a step lacks an input or nothing follows the current step. */
  readonly runAll: string | null;
}

export interface RunReachFacts {
  /** The runner's progress, in the Workflow's order. */
  readonly progress: Readonly<Record<string, StepProgressState>>;
  readonly current: CurrentStep | null;
  readonly kindOf: (stepKey: string) => StepKind | null;
  readonly startOf: (stepKey: string) => WorkflowStepStart | null;
  readonly plans: ReadonlyMap<string, StepPlan>;
}

export const NO_REACH: RunReach = { runTo: new Set(), runAll: null };

const SETTLED: ReadonlySet<StepProgressState> = new Set<StepProgressState>(["done", "skipped"]);

export function runReach({ progress, current, kindOf, startOf, plans }: RunReachFacts): RunReach {
  if (current === null || (current.state !== "ready" && current.state !== "running")) return NO_REACH;
  const ahead = Object.keys(progress)
    .slice(current.position - 1)
    .filter((stepKey) => stepKey === current.stepKey || !SETTLED.has(progress[stepKey] ?? "not_due"));
  const runTo = new Set<string>();
  // The run stops before a step that waits for someone, or at the end.
  const stopsBefore = (stepKey: string | undefined) => stepKey === undefined || startOf(stepKey) === "on_request" || kindOf(stepKey) === "person";
  let personBefore = false;
  for (const [index, stepKey] of ahead.entries()) {
    // A running step has what it needs; the steps after it are planned as they stand.
    const plan = plans.get(stepKey);
    const lacking = stepKey === current.stepKey && current.state === "running" ? false : plan === undefined || plan.reasons.length > 0;
    if (lacking) return { runTo, runAll: null };
    if (stepKey !== current.stepKey && !personBefore && stopsBefore(ahead[index + 1])) runTo.add(stepKey);
    personBefore ||= kindOf(stepKey) === "person";
  }
  const last = ahead.at(-1);
  return { runTo, runAll: last === undefined || last === current.stepKey ? null : last };
}
