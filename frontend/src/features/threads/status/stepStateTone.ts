import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { chipToneClass, type ChipTone } from "../../../ui/styles/chipStyles";

/** The chip tone of a Workflow step's progress (T-7), wherever a step's state is shown. */
export const STEP_PROGRESS_TONE: Readonly<Record<StepProgressState, ChipTone>> = {
  not_due: "neutral",
  due: "info",
  in_progress: "info",
  done: "success",
  failed: "danger",
  skipped: "warning",
};

/**
 * The same as classes, for the workflow graph's NodeControls until it renders Chip
 * (baseline entry in shared-components.json); remove it then.
 */
export const STEP_PROGRESS_CHIP: Readonly<Record<StepProgressState, string>> = {
  not_due: chipToneClass(STEP_PROGRESS_TONE.not_due),
  due: chipToneClass(STEP_PROGRESS_TONE.due),
  in_progress: chipToneClass(STEP_PROGRESS_TONE.in_progress),
  done: chipToneClass(STEP_PROGRESS_TONE.done),
  failed: chipToneClass(STEP_PROGRESS_TONE.failed),
  skipped: chipToneClass(STEP_PROGRESS_TONE.skipped),
};
