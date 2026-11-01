import type { ActionRefusal, ThreadViewer, ViewerAction, ViewerActionName } from "../../../api/threads/liveMessages";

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

function listed(viewer: ThreadViewer, action: ViewerActionName, target: string | null): ViewerAction | undefined {
  return (viewer.actions ?? []).find((candidate) => candidate.action === action && (target === null || candidate.target === target));
}

export function actionDecision(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): ActionDecision {
  const found = listed(viewer, action, target);
  if (found === undefined) return NOT_LISTED;
  const refusal = found.refusal ?? null;
  return { allowed: refusal === null, refusal };
}

export function allows(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): boolean {
  return actionDecision(viewer, action, target).allowed;
}

/** An action the screen shows: with the reason it is refused to this viewer, if it is. */
export interface ActionOffer {
  readonly refusal: ActionRefusal | null;
}

/** The action as the screen offers it; `null` when it isn't shown. Module C says what a refusal is about (P-B): one
 * about who the viewer is, or about what must happen first, keeps the action in view with its reason; one about where
 * the Run is now leaves it out. */
export function actionOffer(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): ActionOffer | null {
  const found = listed(viewer, action, target);
  if (found === undefined) return null;
  const refusal = found.refusal ?? null;
  if (refusal === null) return { refusal: null };
  return found.concern === "state" ? null : { refusal };
}
