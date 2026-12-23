import { processTerm } from "../../../api/content/processTerms";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";

/** A fictional listed Workflow for the Workflow lists' tests: named and found by its item ID, the project's own, run in it, of no
 * kind or work area and part of nothing, unless `facts` say otherwise. */
export function listedWorkflow(id: string, facts: Partial<WorkflowSummary> = {}): WorkflowSummary {
  return {
    reference: `${id}@1`,
    name: id,
    description: "",
    stepCount: 1,
    readsSourceVersion: false,
    runsInProject: true,
    abstract: false,
    lifecycle: { state: "active", reason: null, replacedBy: null },
    startsNewWork: true,
    inputs: [],
    purpose: null,
    library: null,
    fromBasis: false,
    partOf: [],
    kindClass: processTerm("Workflow"),
    generalWorkflows: [],
    theme: null,
    searchText: id,
    ...facts,
  };
}
