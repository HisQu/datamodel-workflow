import { findLatestItems, findRoleBindings, readProcessItem } from "../../../api/content/processItemsApi";
import { listWorkflows } from "../../../api/content/workflowsApi";
import type { ProcessReader } from "./processCatalogue";

/**
 * How the Workflow page and a Thread read a Workflow: floating selectors and roles resolve
 * to the latest version in `projectId`; without a project they stay unresolved.
 */
export function projectProcessReader(projectId: string | null, signal: AbortSignal): ProcessReader {
  return {
    readItem: (item) => readProcessItem(item, signal),
    findLatestItems: (itemIds) => (projectId === null ? Promise.resolve(new Map()) : findLatestItems(projectId, itemIds, signal)),
    findRoleBindings: () => (projectId === null ? Promise.resolve(new Map()) : findRoleBindings(projectId, signal)),
    listWorkflows: async () => (projectId === null ? [] : (await listWorkflows(projectId, null, signal)).workflows.map((workflow) => workflow.reference)),
  };
}
