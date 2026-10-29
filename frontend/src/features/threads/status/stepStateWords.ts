import type { TFunction } from "i18next";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import type { LabelledStepState } from "../page/currentStep/stepFocus";

/**
 * The one map of step-state words (W-05, DR-C-03), for the Workflow graph, its outline and the
 * Thread alike: F33's user states and T3 Code's names (F54), and a step whose tool waits for
 * its PC's approval (TR-B1-01). "Due" only means the sequence reached a step, so it reads
 * Ready, and a step it hasn't reached reads Upcoming. Whether a due step still needs input is
 * the status projection's to say (W-22); until then the current step says it by its question.
 */
export const STEP_STATE_WORDS = ["upcoming", "ready", "input", "running", "waitingForApproval", "done", "skipped", "failed"] as const;
export type StepStateWord = (typeof STEP_STATE_WORDS)[number];

const PROGRESS_WORD: Readonly<Record<StepProgressState, StepStateWord>> = {
  not_due: "upcoming",
  due: "ready",
  in_progress: "running",
  done: "done",
  skipped: "skipped",
  failed: "failed",
};

const CURRENT_STEP_WORD: Readonly<Record<LabelledStepState, StepStateWord>> = {
  waitingForYou: "input",
  waitingForApproval: "waitingForApproval",
  running: "running",
  failed: "failed",
};

/** A step's progress in a Thread (T-7) in words. */
export function stepProgressText(state: StepProgressState, t: TFunction): string {
  return stepStateText(PROGRESS_WORD[state], t);
}

/** The state the current step names in its chip (F56) in words. */
export function currentStepStateText(state: LabelledStepState, t: TFunction): string {
  return stepStateText(CURRENT_STEP_WORD[state], t);
}

function stepStateText(word: StepStateWord, t: TFunction): string {
  return t(`threads.stepStates.${word}`);
}
