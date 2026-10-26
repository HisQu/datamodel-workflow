import { readStepCatalogue } from "../../../api/content/authoring/stepCatalogueApi";
import { builtInToolName, type ToolSummary } from "../../../api/content/processDefinitions";
import { readItemListing, readProcessItem, readRoleBindings, type ListedItem } from "../../../api/content/processItemsApi";
import { listWorkflows } from "../../../api/content/workflowsApi";
import type { ProcessReader } from "./processCatalogue";

/**
 * How the Workflow page and a Thread read a Workflow: floating selectors and roles resolve
 * to the latest version in `projectId`; without a project they stay unresolved. The
 * project's item listing is read once per load, for the latest versions, the role
 * bindings and the counts alike.
 */
export function projectProcessReader(projectId: string | null, signal: AbortSignal): ProcessReader {
  let listing: Promise<ReadonlyMap<string, ListedItem>> | null = null;
  const listed = () => {
    listing ??= projectId === null ? Promise.resolve(new Map()) : readItemListing(projectId, signal);
    return listing;
  };
  return {
    readItem: (item) => readProcessItem(item, signal),
    findLatestItems: async (itemIds) => new Map([...(await listed())].filter(([itemId]) => itemIds.has(itemId))),
    findRoleBindings: async () => readRoleBindings([...(await listed()).values()].filter((item) => item.kind === "artifact").map((item) => item.reference), signal),
    listWorkflows: async () => (projectId === null ? [] : (await listWorkflows(projectId, null, signal)).workflows.map((workflow) => workflow.reference)),
    readBuiltInTools: async () => {
      if (projectId === null) {
        return new Map();
      }
      const catalogue = await readStepCatalogue(projectId, signal);
      return new Map(
        catalogue.builtInTools.map((tool): [string, ToolSummary] => [
          tool.reference,
          {
            reference: tool.reference,
            name: builtInToolName(tool.reference) ?? tool.reference,
            outputs: Object.fromEntries(Object.entries(tool.interface.outputs).map(([name, output]) => [name, output.kind])),
            modelUse: tool.modelUse,
          },
        ]),
      );
    },
    countItemsByKind: async () => {
      const counts = new Map<string, number>();
      for (const item of (await listed()).values()) {
        counts.set(item.kind, (counts.get(item.kind) ?? 0) + 1);
      }
      return counts;
    },
  };
}
