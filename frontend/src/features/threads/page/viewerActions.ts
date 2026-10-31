import type { ActionRefusal, ThreadViewer, ViewerActionName } from "../../../api/threads/liveMessages";

/**
 * What the viewer may do in the Run, as module C decides it for them (W-22 slice 2): the same rules its commands
 * apply, so the web offers exactly what the server accepts. `target` names the turn, request or step an action is
 * for. An action the viewer section doesn't list isn't offered.
 */
export interface ActionDecision {
  readonly allowed: boolean;
  /** Why not, when the server says; `null` when allowed or not listed. */
  readonly refusal: ActionRefusal | null;
}

const NOT_LISTED: ActionDecision = { allowed: false, refusal: null };

export function actionDecision(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): ActionDecision {
  const found = (viewer.actions ?? []).find((candidate) => candidate.action === action && (target === null || candidate.target === target));
  if (found === undefined) return NOT_LISTED;
  const refusal = found.refusal ?? null;
  return { allowed: refusal === null, refusal };
}

export function allows(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): boolean {
  return actionDecision(viewer, action, target).allowed;
}

/** Refusals for who the viewer is (P-B): the action stays in view and says why. One for where the Run is now (a step
 * that ran, no active Workflow) leaves it out, as the plans' reach does. */
const FOR_THE_VIEWER: ReadonlySet<ActionRefusal> = new Set<ActionRefusal>(["closed", "saved_not_host", "not_host", "not_own_route", "no_comment_permission"]);

/** An action the screen shows: with the reason it is refused to this viewer, if it is. */
export interface ActionOffer {
  readonly refusal: ActionRefusal | null;
}

/** The action as the screen offers it; `null` when it isn't shown. */
export function actionOffer(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): ActionOffer | null {
  const { allowed, refusal } = actionDecision(viewer, action, target);
  if (allowed) return { refusal: null };
  return refusal !== null && FOR_THE_VIEWER.has(refusal) ? { refusal } : null;
}
