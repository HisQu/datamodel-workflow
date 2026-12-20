import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";

/** The replacement module B stores where the curators say nothing replaces an item (`lifecycle.py` NO_REPLACEMENT). */
export const NO_REPLACEMENT = "none";

/**
 * The draft retired (#251, PG-6): it starts no new work, running work finishes, and its page
 * points to `replacedBy`, the item ID of the Workflow that replaces it, or `NO_REPLACEMENT`
 * (`null` until chosen); `reason` is one line, as module B stores it. Pure.
 */
export function retired(draft: WorkflowContent, replacedBy: string | null, reason: string): WorkflowContent {
  return {
    ...draft,
    lifecycle: { state: "retired", reason: reason.replace(/\s*[\r\n]+\s*/g, " "), replaced_by: replacedBy },
  };
}

/** What still keeps a retirement from being saved: a replacement, or `NO_REPLACEMENT`, and a reason (PS-8). */
export function retirementIncomplete(base: WorkflowContent, draft: WorkflowContent): boolean {
  const lifecycle = draft.lifecycle;
  if (lifecycle?.state !== "retired" || base.lifecycle?.state === "retired") return false;
  return lifecycle.replaced_by == null || (lifecycle.reason ?? "").trim() === "";
}

/** The draft with the lifecycle `base` has: a retirement undone before it is saved. */
export function withBaseLifecycle(base: WorkflowContent, draft: WorkflowContent): WorkflowContent {
  const { lifecycle: _dropped, ...rest } = draft;
  return base.lifecycle === undefined ? rest : { ...rest, lifecycle: base.lifecycle };
}

/** Whether a Workflow in this state may be retired by hand: an active or deprecated one (PG-6). */
export function retirable(content: WorkflowContent): boolean {
  const state = content.lifecycle?.state ?? "active";
  return state === "active" || state === "deprecated";
}

/**
 * The contents a save commits, in order, into one change set. Each commit is a lifecycle
 * transition from the version before (`lifecycle_transition_problem`), and an active item
 * reaches retired only through deprecated (`LIFECYCLE_STATE_MACHINE`): so retiring an active
 * Workflow first saves it deprecated, with the same reason and replacement, which a deprecated
 * item must name (PS-8). Any other draft is one save. Pure.
 */
export function retirementSaves(base: WorkflowContent, draft: WorkflowContent): readonly WorkflowContent[] {
  const from = base.lifecycle?.state ?? "active";
  if (draft.lifecycle?.state !== "retired" || from !== "active") return [draft];
  return [{ ...draft, lifecycle: { ...draft.lifecycle, state: "deprecated" } }, draft];
}
