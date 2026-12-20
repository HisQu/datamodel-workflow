import { useCallback, useMemo } from "react";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import type { UiError } from "../../../../errors/uiError";
import { readEntries } from "../../../../api/threads/threadsApi";
import type { ProjectedStep, StepDetail, ThreadEntry } from "../../../../api/threads/liveMessages";
import { useLoad } from "../../../../shared/loading/useLoad";
import { recordsProblem } from "../../entries/recordedProblems";
import type { LoadedProcess } from "../../../workflows/data/processCatalogue";
import { failedAttemptOf, type FailedAttempt } from "../../entries/turnEnding";
import { pendingSendBack, stepFocus, stepStopped, type SentBack, type StepFocus } from "./stepFocus";
import { stepsInWorkflow, type StepInWorkflow } from "./stepUses";
import type { StepPlansRead } from "./useStepPlans";

export interface StepFocusView extends StepFocus {
  /** The Workflow's steps by progress key; empty while the Workflow is unread. */
  readonly steps: ReadonlyMap<string, StepInWorkflow>;
  /** Each step's plan by progress key, as module B gives it (ADR-0032 D7); empty while unread. */
  readonly plans: ReadonlyMap<string, ThreadStepPlan>;
  /** The open person step's request: from the log held, else read by its number; `null` until read. */
  readonly waitingRequest: ThreadEntry | null;
  /** The project's bindings artifact the Workflow's roles resolved through; `null` without one. */
  readonly bindings: string | null;
  /** The newest entry of the log held that records a problem: where a failed step's attempt says what went wrong. */
  readonly failedAttempt: number | null;
  /** How the failed current step's latest attempt ended, so it says why; `null` otherwise or while not held. */
  readonly failedEnding: FailedAttempt | null;
  /** The send-back the current step waits to be run on, with the comment its run takes; `null` without one. */
  readonly sentBack: SentBack | null;
  /** Why the step's plans or its person request couldn't be read; `null` while both read (A3-11). */
  readonly readFailed: UiError | null;
  /** Reads what failed again. */
  readonly retryRead: () => void;
}

interface StepFocusInput {
  readonly threadId: string;
  readonly process: LoadedProcess | null;
  /** The Workflow's step keys, in order. */
  readonly order: readonly string[];
  /** The step the Run is at, as module C publishes it (W-22). */
  readonly current: ProjectedStep | null;
  /** Each step with its latest attempt, as module C publishes them (WD-4). */
  readonly attempts: readonly StepDetail[];
  readonly entries: readonly ThreadEntry[];
  readonly openHumanStepEntry: number | null;
  readonly plans: StepPlansRead;
}

const NO_STEPS: ReadonlyMap<string, StepInWorkflow> = new Map();

/** The current step, every step of the Workflow and its plan, from module C's projection and module B's step plans. */
export function useStepFocus({
  threadId,
  process,
  order,
  current,
  attempts,
  entries,
  openHumanStepEntry,
  plans: read,
}: StepFocusInput): StepFocusView {
  const { plans, failed: plansFailed, retry: retryPlans } = read;
  const steps = useMemo(() => (process === null ? NO_STEPS : stepsInWorkflow(process)), [process]);
  const {
    request: waitingRequest,
    failed: requestFailed,
    retry: retryRequest,
  } = useWaitingRequest(threadId, entries, openHumanStepEntry);
  const failedAttempt = useMemo(() => entries.findLast(recordsProblem)?.number ?? null, [entries]);
  const failedRequest =
    current != null && stepStopped(current.display_state)
      ? (attempts.find((step) => step.step_key === current.step_key)?.attempt?.request_entry ?? null)
      : null;
  const failedEnding = useMemo(() => failedAttemptOf(entries, failedRequest), [entries, failedRequest]);
  return useMemo(() => {
    // Module B names a reason a value does not fit: Run waits, though C says Ready.
    const focus = stepFocus({
      order,
      current,
      planLacksInput: (stepKey) => (plans.get(stepKey)?.reasons.length ?? 0) > 0,
    });
    const sentBack = pendingSendBack(entries, focus.current);
    const readFailed = plansFailed ?? requestFailed;
    const retryRead = () => {
      if (plansFailed !== null) retryPlans();
      if (requestFailed !== null) retryRequest();
    };
    return {
      ...focus,
      steps,
      plans,
      waitingRequest,
      bindings: process?.catalogue.bindings ?? null,
      failedAttempt,
      failedEnding,
      sentBack,
      readFailed,
      retryRead,
    };
  }, [
    order,
    current,
    waitingRequest,
    steps,
    plans,
    process,
    failedAttempt,
    failedEnding,
    entries,
    plansFailed,
    requestFailed,
    retryPlans,
    retryRequest,
  ]);
}

interface WaitingRequestRead {
  readonly request: ThreadEntry | null;
  /** Why the read of that entry failed (A3-11). */
  readonly failed: UiError | null;
  readonly retry: () => void;
}

/** The waiting request's entry by its exact number: the log held has it, or one read of that entry. */
function useWaitingRequest(
  threadId: string,
  entries: readonly ThreadEntry[],
  number: number | null,
): WaitingRequestRead {
  const held = useMemo(
    () => (number === null ? null : (entries.find((entry) => entry.number === number) ?? null)),
    [entries, number],
  );
  const load = useCallback(
    async (signal: AbortSignal) =>
      number === null || held !== null
        ? null
        : ((await readEntries(threadId, number - 1, 1, signal)).entries.find((entry) => entry.number === number) ??
          null),
    [threadId, number, held],
  );
  const { state: read, reload } = useLoad(load);
  const found = held ?? (read.status === "loaded" ? read.value : null);
  return {
    request: found?.payload.kind === "human_step_requested" ? found : null,
    failed: held === null && read.status === "failed" ? read.error : null,
    retry: reload,
  };
}
