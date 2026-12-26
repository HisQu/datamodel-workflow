import type { ProjectedStep, StepDisplayState, ThreadEntry } from "../../../../api/threads/liveMessages";
import type { LogFollowPlace } from "../../entries/logFollow";

/**
 * What the current step offers (F33, R-4): Run when Ready, a question when it needs input, the
 * person's answer, the approval it waits for, Try again when it failed, nothing while it runs.
 * Module C decides which step is current and its state (W-22, `current_step`); this only
 * chooses what the step offers for it, and module B's plan may still hold a Ready step at
 * Needs input when a value does not fit.
 */
export type CurrentStepState = "needsInput" | "ready" | "waitingForYou" | "waitingForApproval" | "running" | "failed";

export interface CurrentStep {
  readonly stepKey: string;
  /** 1-based, in the Workflow's order. */
  readonly position: number;
  readonly state: CurrentStepState;
  /** Its state as module C shows it: the word its chip says, the same as on the graph. */
  readonly shown: StepDisplayState;
}

export interface StepFocus {
  /** `null` when no step is current: the Workflow is done, left, or not reached any step. */
  readonly current: CurrentStep | null;
}

export interface StepFocusFacts {
  /** The Workflow's step keys, in order. */
  readonly order: readonly string[];
  /** The step the Run is at, as module C publishes it (`projection.current_step`). */
  readonly current: ProjectedStep | null;
  /** Module B's plan names a reason the step's values don't fit (ADR-0032 D7). */
  readonly planLacksInput: (stepKey: string) => boolean;
}

/** What a current step offers in each state C shows; a settled or upcoming step is never current. */
const OFFERED: Readonly<Record<StepDisplayState, CurrentStepState | null>> = {
  ready: "ready",
  needs_input: "needsInput",
  input: "waitingForYou",
  approval: "waitingForApproval",
  offline: "running",
  slot: "running",
  queued: "running",
  running: "running",
  failed: "failed",
  // Stopped by its person: it offers what a failed step offers, Try again and Change step.
  cancelled: "failed",
  upcoming: null,
  done: null,
  checks_failed: null,
  skipped: null,
  deferred: null,
};

/** Whether a step C shows has stopped and waits for its person to try again: failed or cancelled. */
export function stepStopped(state: StepDisplayState): boolean {
  return OFFERED[state] === "failed";
}

/** The current step C names, with what it offers. Pure, so each state is tested in one place. */
export function stepFocus({ order, current, planLacksInput }: StepFocusFacts): StepFocus {
  const offered = current === null ? null : OFFERED[current.display_state];
  const position = current === null ? -1 : order.indexOf(current.step_key);
  if (current === null || offered === null || position < 0) return { current: null };
  const state = offered === "ready" && planLacksInput(current.step_key) ? "needsInput" : offered;
  return { current: { stepKey: current.step_key, position: position + 1, state, shown: current.display_state } };
}

/**
 * Where the log's following keeps the view (`LogFollowPlace`). Without a waiting person step, the pane's end. While one
 * waits (`request`), it holds the view, so new entries don't move it (usability round 2, 4 Nov), until `viewer` asks the
 * agent something after it asked: that question and its answer, which the log adds above the step, are then kept in
 * view (Bärbel's session, 26 Nov). A step that asks anew is a newer request, which holds the view again.
 */
export function logFollowPlace(
  request: ThreadEntry | null,
  entries: readonly ThreadEntry[],
  viewer: string | null,
): LogFollowPlace {
  if (request === null) return "paneEnd";
  const asked = entries.some((entry) => entry.number > request.number && isMessageBy(entry, viewer));
  return asked ? "newestEntry" : "held";
}

/** A message `viewer` wrote. */
function isMessageBy(entry: ThreadEntry, viewer: string | null): boolean {
  return entry.payload.kind === "message" && entry.author.kind === "user" && entry.author.user_id === viewer;
}

/**
 * The current step as its changed values leave it (ADR-0032 D7): while values are changed,
 * a Ready or Needs input step is what module B's plan for those values says, Ready only with
 * no reason left; `pending` while that answer has not come, so Run waits for it, and so does
 * Try again on a failed step, which stays failed (review P2-01).
 */
export function withDraft(
  current: CurrentStep | null,
  drafting: boolean,
  draftReasons: number | null,
): { readonly current: CurrentStep | null; readonly pending: boolean } {
  if (
    current === null ||
    !drafting ||
    (current.state !== "ready" && current.state !== "needsInput" && current.state !== "failed")
  ) {
    return { current, pending: false };
  }
  if (draftReasons === null) return { current, pending: true };
  if (current.state === "failed") return { current, pending: false };
  return { current: { ...current, state: draftReasons === 0 ? "ready" : "needsInput" }, pending: false };
}

/** A curator's send-back to a step that has not run since: its next run takes the comment as input (ADR-0026 Q6). */
export interface SentBack {
  /** The log entry of the send-back. */
  readonly entry: number;
  readonly comment: string | null;
}

/**
 * The newest send-back to the current step that no turn of it took up yet, as module C's fold keeps it for the step's
 * next turn (`sent_back_comments`), while the step waits to be run; `null` otherwise or without one in the log held.
 * After a send-back nothing runs until someone runs the step (ADR-0026, "a click is required"), so the step says why it
 * waits (14 Dec: "why is nothign being done after i did the send back?").
 */
export function pendingSendBack(entries: readonly ThreadEntry[], current: CurrentStep | null): SentBack | null {
  if (current === null || (current.state !== "ready" && current.state !== "needsInput")) return null;
  for (const { number, payload } of entries.toReversed()) {
    if (
      (payload.kind === "turn_requested" || payload.kind === "tool_turn_requested") &&
      payload.step_key === current.stepKey
    )
      return null;
    if (
      payload.kind === "human_input" &&
      payload.review?.decision === "request_changes" &&
      payload.review.send_back_to === current.stepKey
    )
      return { entry: number, comment: payload.comment };
  }
  return null;
}
