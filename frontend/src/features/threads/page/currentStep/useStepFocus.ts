import { useMemo } from "react";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import type { LoadedProcess } from "../../../workflows/data/processCatalogue";
import { stepFocus, type StepFocus } from "./stepFocus";
import { inputsOfStep, missingInputs } from "./stepInputs";
import { stepsInWorkflow, type StepInWorkflow } from "./stepUses";

export interface StepFocusView extends StepFocus {
  /** The Workflow's steps by progress key; empty while the Workflow is unread. */
  readonly steps: ReadonlyMap<string, StepInWorkflow>;
  /** The open person step's request, when the log holds it. */
  readonly waitingRequest: ThreadEntry | null;
}

interface StepFocusInput {
  readonly process: LoadedProcess | null;
  readonly progress: Readonly<Record<string, StepProgressState>>;
  readonly entries: readonly ThreadEntry[];
  readonly runningStep: string | null;
  readonly openHumanStepEntry: number | null;
  readonly threadHasSubject: boolean;
}

const NO_STEPS: ReadonlyMap<string, StepInWorkflow> = new Map();

/** The current step and the upcoming ones, from the runner's progress and the Workflow's declarations. */
export function useStepFocus({ process, progress, entries, runningStep, openHumanStepEntry, threadHasSubject }: StepFocusInput): StepFocusView {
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
      waitingStep,
      lacksInput: (stepKey) => {
        const step = steps.get(stepKey);
        return step !== undefined && missingInputs(inputsOfStep(step, { threadHasSubject, progressOf: (key) => progress[key] })).length > 0;
      },
      startOf: (stepKey) => steps.get(stepKey)?.start ?? null,
    });
    return { ...focus, steps, waitingRequest };
  }, [progress, runningStep, waitingRequest, steps, threadHasSubject]);
}
