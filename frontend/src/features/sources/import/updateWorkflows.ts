import { useCallback } from "react";
import { listWorkflows, type WorkflowSummary } from "../../../api/content/workflowsApi";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";

/** The project's Workflows that read the bound source version: those that can update a corpus from a source (content.md D-18). */
export function useUpdateWorkflows(projectId: string): LoadHandle<readonly WorkflowSummary[]> {
  const load = useCallback(async (signal: AbortSignal) => (await listWorkflows(projectId, null, signal)).workflows.filter((workflow) => workflow.readsSourceVersion), [projectId]);
  return useLoad(load);
}

/** The chosen Workflow, or the first that fits while the person has chosen none. */
export function chosenWorkflow(chosen: string, workflows: readonly WorkflowSummary[]): string | null {
  return workflows.find((workflow) => workflow.reference === chosen)?.reference ?? workflows[0]?.reference ?? null;
}
