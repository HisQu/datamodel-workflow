import { useCallback, useMemo } from "react";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import { readEntries } from "../../../../api/threads/threadsApi";
import type { ProjectedStep, ThreadEntry } from "../../../../api/threads/liveMessages";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import { useLoad } from "../../../../shared/loading/useLoad";
import type { LoadedProcess } from "../../../workflows/data/processCatalogue";
import { stepFocus, type StepFocus } from "./stepFocus";
import { stepsInWorkflow, type StepInWorkflow } from "./stepUses";

export interface StepFocusView extends StepFocus {
  /** The Workflow's steps by progress key; empty while the Workflow is unread. */
  readonly steps: ReadonlyMap<string, StepInWorkflow>;
  /** Each step's plan by progress key, as module B gives it (ADR-0032 D7); empty while unread. */
  readonly plans: ReadonlyMap<string, ThreadStepPlan>;
  /** The open person step's request: from the log held, else read by its number; `null` until read. */
  readonly waitingRequest: ThreadEntry | null;
  /** The project's bindings artifact the Workflow's roles resolved through; `null` without one. */
  readonly bindings: string | null;
}

interface StepFocusInput {
  readonly threadId: string;
  readonly process: LoadedProcess | null;
  readonly progress: Readonly<Record<string, StepProgressState>>;
  readonly entries: readonly ThreadEntry[];
  readonly runningStep: string | null;
  /** The open turn waits for its tool's approval on the host's PC (TR-B1-01). */
  readonly awaitsApproval: boolean;
  /** The person step waiting for its answer, as module C names it (W-22). */
  readonly waitingStep: string | null;
  readonly openHumanStepEntry: number | null;
  /** Each step as module C shows it (W-22): `needs_input` when a person gives an input first. */
  readonly steps: readonly ProjectedStep[];
  readonly plans: ReadonlyMap<string, ThreadStepPlan>;
}

const NO_STEPS: ReadonlyMap<string, StepInWorkflow> = new Map();

/** The current step, every step of the Workflow and its plan, from module C's projection and module B's step plans. */
export function useStepFocus({ threadId, process, progress, entries, runningStep, awaitsApproval, waitingStep, openHumanStepEntry, steps: shown, plans }: StepFocusInput): StepFocusView {
  const steps = useMemo(() => (process === null ? NO_STEPS : stepsInWorkflow(process)), [process]);
  const waitingRequest = useWaitingRequest(threadId, entries, openHumanStepEntry);
  const needsInput = useMemo(() => new Set(shown.flatMap((step) => (step.display_state === "needs_input" ? [step.step_key] : []))), [shown]);
  return useMemo(() => {
    const focus = stepFocus({
      progress,
      runningStep,
      awaitsApproval,
      waitingStep,
      // Run waits while module C says a person gives an input first, or module B names a reason a value does not fit.
      lacksInput: (stepKey) => needsInput.has(stepKey) || (plans.get(stepKey)?.reasons.length ?? 0) > 0,
    });
    return { ...focus, steps, plans, waitingRequest, bindings: process?.catalogue.bindings ?? null };
  }, [progress, runningStep, awaitsApproval, waitingStep, needsInput, waitingRequest, steps, plans, process]);
}

/** The waiting request's entry by its exact number: the log held has it, or one read of that entry. */
function useWaitingRequest(threadId: string, entries: readonly ThreadEntry[], number: number | null): ThreadEntry | null {
  const held = useMemo(() => (number === null ? null : (entries.find((entry) => entry.number === number) ?? null)), [entries, number]);
  const load = useCallback(
    async (signal: AbortSignal) => (number === null || held !== null ? null : ((await readEntries(threadId, number - 1, 1, signal)).entries.find((entry) => entry.number === number) ?? null)),
    [threadId, number, held],
  );
  const read = useLoad(load).state;
  const found = held ?? (read.status === "loaded" ? read.value : null);
  return found?.payload.kind === "human_step_requested" ? found : null;
}
