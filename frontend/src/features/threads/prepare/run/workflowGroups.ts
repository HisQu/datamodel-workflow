import { itemIdOf } from "../../../../api/content/processDefinitions";
import type { WorkflowSummary } from "../../../../api/content/workflowsApi";

/** The chooser's own group names (`threads.prepare.run.groups.*`). */
export type WorkflowGroupName = "favourites" | "project" | "basis" | "parts";

/** One group of the Workflow chooser, in the order shown (F97). */
export interface WorkflowGroup {
  readonly name: WorkflowGroupName;
  readonly workflows: readonly WorkflowSummary[];
  /** Folded away until opened: rarely started alone. */
  readonly folded: boolean;
  /** Its rows say where each comes from, as no heading does. */
  readonly marksOrigin: boolean;
}

/**
 * The chooser's groups (F97): favourites first, then the project's Workflows, the DMW
 * basis, and last the parts of other Workflows, folded; each Workflow in one group only,
 * empty groups left out. What a Workflow is comes from the listing (`fromBasis`, `partOf`);
 * within a group, those the project runs come first, in the server's order.
 *
 * Kinds slot in here, and only here: once the listing names a Workflow's kind (its purpose
 * as a more specific Workflow class, item-specialization), split `project` and `basis` into
 * a group per kind, titled with the kind's label from the server. The chooser renders the
 * groups this returns and holds no list of kinds.
 */
export function workflowGroups(workflows: readonly WorkflowSummary[], favourites: ReadonlySet<string>): readonly WorkflowGroup[] {
  const ordered = [...workflows.filter((workflow) => workflow.runsInProject), ...workflows.filter((workflow) => !workflow.runsInProject)];
  const starred = (workflow: WorkflowSummary) => favourites.has(itemIdOf(workflow.reference));
  const rest = ordered.filter((workflow) => !starred(workflow));
  const whole = rest.filter((workflow) => workflow.partOf.length === 0);
  const groups: WorkflowGroup[] = [
    { name: "favourites", workflows: ordered.filter(starred), folded: false, marksOrigin: true },
    { name: "project", workflows: whole.filter((workflow) => !workflow.fromBasis), folded: false, marksOrigin: false },
    { name: "basis", workflows: whole.filter((workflow) => workflow.fromBasis), folded: false, marksOrigin: false },
    { name: "parts", workflows: rest.filter((workflow) => workflow.partOf.length > 0), folded: true, marksOrigin: true },
  ];
  return groups.filter((group) => group.workflows.length > 0);
}
