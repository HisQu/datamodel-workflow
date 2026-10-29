import { itemIdOf } from "../../../api/content/processDefinitions";
import { processTerm } from "../../../api/content/processTerms";
import type { GeneralWorkflow, WorkflowSummary } from "../../../api/content/workflowsApi";

/** The groups of a Workflow list (`workflows.list.groups.*`). */
export type WorkflowGroupName = "favourites" | "project" | "basis" | "parts";

/** What a kind group's Workflows are more specific kinds of (processes.md P-19): a general
 * Workflow, or a Workflow class narrower than `dmwp:Workflow` (a purpose's). */
export type WorkflowKind =
  | { readonly key: string; readonly general: GeneralWorkflow }
  | { readonly key: string; readonly classIri: string };

/** One group of a Workflow list, in the order shown (F97, F111). */
export interface WorkflowGroup {
  readonly name: WorkflowGroupName;
  /** The kind its Workflows share, after the group of its origin; `null` for that group itself. */
  readonly kind: WorkflowKind | null;
  readonly workflows: readonly WorkflowSummary[];
  /** Folded away until opened: rarely started alone. */
  readonly folded: boolean;
  /** Its rows say where each comes from, as no heading does. */
  readonly marksOrigin: boolean;
}

/**
 * The groups of every Workflow list, the Thread view's chooser and the Workflows sidebar alike
 * (F97, F111): favourites first, then the project's Workflows, the DMW
 * basis, and last the parts of other Workflows, folded; each Workflow in one group only,
 * empty groups left out. What a Workflow is comes from the listing (`fromBasis`, `partOf`);
 * within a group, those the project runs come first, in the server's order.
 *
 * Kinds (processes.md P-19): `project` and `basis` each split into the Workflows of no kind
 * and, after them, one group per kind, in the order of their first Workflow: a kind the project
 * runs before one it doesn't, as for the Workflows themselves. A Workflow's kind is the general
 * Workflow it is a kind of, else its class where that is narrower than `dmwp:Workflow`. The
 * list titles a kind group with the server's words and holds no list of kinds.
 */
export function workflowGroups(workflows: readonly WorkflowSummary[], favourites: ReadonlySet<string>): readonly WorkflowGroup[] {
  const ordered = [...workflows.filter((workflow) => workflow.runsInProject), ...workflows.filter((workflow) => !workflow.runsInProject)];
  const starred = (workflow: WorkflowSummary) => favourites.has(itemIdOf(workflow.reference));
  const rest = ordered.filter((workflow) => !starred(workflow));
  const whole = rest.filter((workflow) => workflow.partOf.length === 0);
  const groups: WorkflowGroup[] = [
    { name: "favourites", kind: null, workflows: ordered.filter(starred), folded: false, marksOrigin: true },
    ...byKind("project", whole.filter((workflow) => !workflow.fromBasis)),
    ...byKind("basis", whole.filter((workflow) => workflow.fromBasis)),
    { name: "parts", kind: null, workflows: rest.filter((workflow) => workflow.partOf.length > 0), folded: true, marksOrigin: true },
  ];
  return groups.filter((group) => group.workflows.length > 0);
}

function byKind(name: WorkflowGroupName, workflows: readonly WorkflowSummary[]): WorkflowGroup[] {
  const kinds = new Map<string, { kind: WorkflowKind; workflows: WorkflowSummary[] }>();
  const plain: WorkflowSummary[] = [];
  for (const workflow of workflows) {
    const kind = kindOf(workflow);
    if (kind === null) {
      plain.push(workflow);
    } else {
      const group = kinds.get(kind.key) ?? { kind, workflows: [] };
      group.workflows.push(workflow);
      kinds.set(kind.key, group);
    }
  }
  return [
    { name, kind: null, workflows: plain, folded: false, marksOrigin: false },
    ...[...kinds.values()].map((group) => ({ name, kind: group.kind, workflows: group.workflows, folded: false, marksOrigin: false })),
  ];
}

function kindOf(workflow: WorkflowSummary): WorkflowKind | null {
  if (workflow.kindOf !== null) {
    return { key: `item:${itemIdOf(workflow.kindOf.reference)}`, general: workflow.kindOf };
  }
  return workflow.kindClass === processTerm("Workflow") ? null : { key: `class:${workflow.kindClass}`, classIri: workflow.kindClass };
}
