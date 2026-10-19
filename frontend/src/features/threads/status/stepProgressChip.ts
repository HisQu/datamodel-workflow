import type { StepProgressState } from "../../../api/threads/threadDecoders";

/** The chip class of a Workflow step's progress (T-7), wherever a step's state is shown. */
export const STEP_PROGRESS_CHIP: Readonly<Record<StepProgressState, string>> = {
  not_due: "",
  due: "app-chip-info",
  in_progress: "app-chip-info",
  done: "app-chip-success",
  failed: "app-chip-danger",
  skipped: "app-chip-warning",
};
