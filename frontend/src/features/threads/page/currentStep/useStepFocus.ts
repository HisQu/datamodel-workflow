import { useMemo } from "react";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import type { LoadedProcess } from "../../../workflows/data/processCatalogue";
import { stepFocus, type StepFocus } from "./stepFocus";
import { stepsInWorkflow, type StepInWorkflow } from "./stepUses";

export interface StepFocusView extends StepFocus {
  /** The Workflow's steps by progress key; empty while the Workflow is unread. */
  readonly steps: ReadonlyMap<string, StepInWorkflow>;
  /** Each step's plan by progress key, as module B gives it (ADR-0032 D7); empty while unread. */
  readonly plans: ReadonlyMap<string, ThreadStepPlan>;
  /** The open person step's request, when the log holds it. */
  readonly waitingRequest: ThreadEntry | null;
  /** The project's bindings artifact the Workflow's roles resolved through; `null` without one. */
  readonly bindings: string | null;
}

interface StepFocusInput {
  readonly process: LoadedProcess | null;
  readonly progress: Readonly<Record<string, StepProgressState>>;
  readonly entries: readonly ThreadEntry[];
  readonly runningStep: string | null;
  /** The open turn waits for its tool's approval on the host's PC (TR-B1-01). */
  readonly awaitsApproval: boolean;
  readonly openHumanStepEntry: number | null;
  readonly plans: ReadonlyMap<string, ThreadStepPlan>;
}

const NO_STEPS: ReadonlyMap<string, StepInWorkflow> = new Map();

/** The current step, every step of the Workflow and its plan, from the runner's progress and module B's step plans. */
export function useStepFocus({ process, progress, entries, runningStep, awaitsApproval, openHumanStepEntry, plans }: StepFocusInput): StepFocusView {
  const steps = useMemo(() => (process === null ? NO_STEPS : stepsInWorkflow(process)), [process]);
  const waitingRequest = useMemo(
    () => (openHumanStepEntry === null ? null : entries.find((entry) => entry.number === openHumanStepEntry && entry.payload.kind === "human_step_requested") ?? null),
    [entries, openHumanStepEntry],
  );
  return useMemo(() => {
    const waitingStep = waitingRequest?.payload.kind === "human_step_requested" ? waitingRequest.payload.step_key : null;
    const focus = stepFocus({
      progress,
      runningStep,
      awaitsApproval,
      waitingStep,
      // Run waits while module B names a reason: a required input with no value, or one that does not fit.
      lacksInput: (stepKey) => (plans.get(stepKey)?.reasons.length ?? 0) > 0,
    });
    return { ...focus, steps, plans, waitingRequest, bindings: process?.catalogue.bindings ?? null };
  }, [progress, runningStep, awaitsApproval, waitingRequest, steps, plans, process]);
}
