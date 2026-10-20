import { useCallback } from "react";
import { findLatestItems, readProcessItem } from "../../../api/content/processItemsApi";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import { loadProcess, type LoadedProcess } from "../../workflows/data/processCatalogue";

/**
 * The Thread's Workflow with its steps, read once per Thread page: the steps panel, the
 * graph and the log name steps from it. `null` for a Thread without a Workflow.
 */
export function useThreadProcess(workflow: string | null, projectId: string): LoadHandle<LoadedProcess | null> {
  const load = useCallback(
    (signal: AbortSignal) =>
      workflow === null
        ? Promise.resolve(null)
        : loadProcess(workflow, {
            readItem: (item) => readProcessItem(item, signal),
            findLatestItems: (itemIds) => findLatestItems(projectId, itemIds, signal),
          }),
    [workflow, projectId],
  );
  return useLoad(load);
}
