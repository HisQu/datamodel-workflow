import { readRemedy, type AccessRemedy, type Decision, type RefusalConcern } from "../../../api/access/decisions";
import type { ThreadViewer, ViewerAction, ViewerActionName } from "../../../api/threads/liveMessages";

/**
 * What the viewer may do in the Run, as module C decides it for them (W-22 slice 2): the same rules its commands
 * apply, so the web offers exactly what the server accepts. `target` names the turn, request or step an action is
 * for. An action the viewer section doesn't list isn't offered. A permission the viewer lacks is module A's refusal,
 * with A's remedy (SOT-02, GS-8).
 */
export type ViewerRefusal = NonNullable<ViewerAction["refusal"]>;

export interface ActionDecision {
  readonly allowed: boolean;
  /** Why not, when the server says; `null` when allowed or not listed. */
  readonly refusal: ViewerRefusal | null;
  readonly concern: RefusalConcern | null;
  /** What would open it, for a permission the viewer lacks. */
  readonly remedy: AccessRemedy | null;
}

const NOT_LISTED: ActionDecision = { allowed: false, refusal: null, concern: null, remedy: null };

function listed(viewer: ThreadViewer, action: ViewerActionName, target: string | null): ViewerAction | undefined {
  return (viewer.actions ?? []).find((candidate) => candidate.action === action && (target === null || candidate.target === target));
}

export function actionDecision(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): ActionDecision {
  const found = listed(viewer, action, target);
  if (found === undefined) return NOT_LISTED;
  const refusal = found.refusal ?? null;
  return { allowed: refusal === null, refusal, concern: found.concern ?? null, remedy: readRemedy(found.remedy) };
}

export function allows(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): boolean {
  return actionDecision(viewer, action, target).allowed;
}

/** The decision in the shape every module's refusal is shown in, asked for in the Run's project. */
export function asDecision(decision: ActionDecision, projectId: string): Decision {
  return { refusal: decision.refusal, concern: decision.concern, remedy: decision.remedy, projectId };
}

/** Module A's name for the right to propose changes: what forking and running a Run on one's own PC need first. */
const PROPOSING = "propose";

/**
 * A refusal for what the Run's Workflow needs of whoever runs it (`RunAdmission`), which the action's button shows locked
 * with module A's remedy, as the start does; `undefined` for any other answer. A person without the right to propose
 * changes never had these actions: the screen leaves them out, or says why its own way, as for every action they lack
 * (the orchestrator's walk on 710adf694: a reader's locked Fork named only Propose on a release Run).
 */
export function lackedRunPermission(decision: ActionDecision, projectId: string): Decision | undefined {
  return decision.refusal === "missing_permission" && decision.remedy?.needs !== PROPOSING ? asDecision(decision, projectId) : undefined;
}

/**
 * Module C's decision on answering the waiting step where a saved Run's host lacks what its Workflow needs, so nobody
 * answers it there (`host_lacks_permission`, with the host's remedy); `null` otherwise. The step says so and offers
 * the fork, its one place (the orchestrator's walk on 710adf694).
 */
export function heldByItsHost(viewer: ThreadViewer): ActionDecision | null {
  const answering = actionDecision(viewer, "answer_request");
  return answering.refusal === "host_lacks_permission" ? answering : null;
}

/** An action the screen shows: with the reason it is refused to this viewer, if it is. */
export interface ActionOffer {
  readonly refusal: ViewerRefusal | null;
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
