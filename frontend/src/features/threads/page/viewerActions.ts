import { readRemedy, type AccessRemedy, type Decision, type RefusalConcern } from "../../../api/access/decisions";
import type { ThreadViewer, ViewerAction, ViewerActionName } from "../../../api/threads/liveMessages";

/**
 * What the viewer may do in the Run, as module C decides it for them (W-22 slice 2): the same rules its commands
 * apply, so the web offers exactly what the server accepts. `target` names the turn, request or step an action is
 * for. An action the viewer section doesn't list isn't offered. A permission the viewer lacks is module A's refusal,
 * with A's remedy (SOT-02, GS-8).
 */
export type ViewerRefusal = NonNullable<ViewerAction["refusal"]>;
/** Whose need a permission the viewer lacks is, as module C says: the action's own right, or what the Run's process
 * schema needs of whoever answers or hosts it. */
export type PermissionSource = NonNullable<ViewerAction["permission_source"]>;

export interface ActionDecision {
  readonly allowed: boolean;
  /** Why not, when the server says; `null` when allowed or not listed. */
  readonly refusal: ViewerRefusal | null;
  readonly concern: RefusalConcern | null;
  /** What would open it, for a permission the viewer lacks. */
  readonly remedy: AccessRemedy | null;
  /** Whose need that permission is; `null` on any other answer. */
  readonly source: PermissionSource | null;
}

const NOT_LISTED: ActionDecision = { allowed: false, refusal: null, concern: null, remedy: null, source: null };

function listed(viewer: ThreadViewer, action: ViewerActionName, target: string | null): ViewerAction | undefined {
  return (viewer.actions ?? []).find((candidate) => candidate.action === action && (target === null || candidate.target === target));
}

export function actionDecision(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): ActionDecision {
  const found = listed(viewer, action, target);
  if (found === undefined) return NOT_LISTED;
  const refusal = found.refusal ?? null;
  return { allowed: refusal === null, refusal, concern: found.concern ?? null, remedy: readRemedy(found.remedy), source: found.permission_source ?? null };
}

export function allows(viewer: ThreadViewer, action: ViewerActionName, target: string | null = null): boolean {
  return actionDecision(viewer, action, target).allowed;
}

/** The decision in the shape every module's refusal is shown in, asked for in the Run's project. */
export function asDecision(decision: ActionDecision, projectId: string): Decision {
  return { refusal: decision.refusal, concern: decision.concern, remedy: decision.remedy, projectId };
}

/**
 * A refusal for what the Run's process schema needs of whoever runs it (`RunAdmission`), which the action's button shows
 * locked with module A's remedy, as the start does; `undefined` for any other answer. Module C says which need it is
 * (Sol's round on 2912df2bd, P2 3). A person without the action's own right never had it: the screen leaves it out, or
 * says why its own way, as for every action they lack (the orchestrator's walk on 710adf694).
 */
export function lackedRunPermission(decision: ActionDecision, projectId: string): Decision | undefined {
  return lacksForProcessSchema(decision) ? asDecision(decision, projectId) : undefined;
}

function lacksForProcessSchema(decision: ActionDecision): boolean {
  return decision.refusal === "missing_permission" && decision.source === "process_schema";
}

/**
 * Module C refuses the viewer a fork at the Run's latest entry for what its process schema needs now
 * (`fork_at_latest`): Fork stays, as an earlier entry's process schema may need nothing, but nothing offers it as the
 * way on, which would end only in that refusal (the orchestrator's walk on d0763d1ea, fault 3).
 */
export function forkAtLatestLacking(viewer: ThreadViewer): boolean {
  return lacksForProcessSchema(actionDecision(viewer, "fork_at_latest"));
}

/**
 * The step its host can't answer offers this viewer the fork at the latest entry, the one place it is then offered;
 * where it offers none, the header keeps Fork, the way to a fork at an earlier entry (Sol's round on 07cdaf562, P2 1).
 */
export function heldStepOffersFork(viewer: ThreadViewer): boolean {
  return heldByItsHost(viewer) !== null && !forkAtLatestLacking(viewer);
}

/** How the fork at the Run's latest entry is offered beside its step: as the way on, or as one more action. */
export type LatestForkOffer = "leading" | "secondary";

/**
 * How the header and the message box offer the fork at the Run's latest entry, alike (Sol's round on 07cdaf562, P2 3):
 * not at all to a viewer without the right to open a fork (`mayOpen`), nor where the held step offers it; as the way on
 * to a viewer who can't write, where it would start; else as one more action, which also leads to a fork at an earlier
 * entry where module C refuses this one for the Run's process schema (the orchestrator's walk on d0763d1ea, fault 3).
 */
export function latestForkOffer(viewer: ThreadViewer, mayOpen: boolean): LatestForkOffer | null {
  if (!mayOpen || heldStepOffersFork(viewer)) return null;
  return allows(viewer, "post_message") || forkAtLatestLacking(viewer) ? "secondary" : "leading";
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
