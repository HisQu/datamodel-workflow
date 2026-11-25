import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import type { ItemTarget } from "../../processAuthoring";
import { heldWorkflow } from "../../workflowSaving";

/**
 * The name of another of the project's own Workflows that a save of `name` would continue, where
 * the save creates one: a new Workflow, or a library Workflow's copy. Module B makes such a save
 * that Workflow's next version (named versions, WN-4), so the editor names the clash instead of
 * promising a new one or a copy (review of E3, P2-1 and P2-2). `null` for a free name, for an
 * edit of the project's own Workflow, and for the copy saved again under its own name.
 */
export function takenName(offered: readonly WorkflowSummary[], name: string, target: ItemTarget): string | null {
  if (target.base !== null && target.derivation === null) return null;
  const held = heldWorkflow(offered, name);
  if (held === null || held.library !== null) return null;
  const heldId = held.reference.split("@")[0];
  return heldId === target.itemId || heldId === (target.base === null ? undefined : target.derivation?.itemId) ? null : held.name;
}
