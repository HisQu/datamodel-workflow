import { useCallback } from "react";
import { findLatestItems, readProcessItem } from "../../../api/content/processItemsApi";
import { useProjects } from "../../../projects/projectContext";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import { loadProcess, type LoadedProcess, type ProcessReader } from "./processCatalogue";

/**
 * A Workflow version and everything the view can open from it. Floating artifact reads
 * resolve to the latest version in the chosen project; without one they stay unresolved.
 */
export function useProcess(reference: string): LoadHandle<LoadedProcess> {
  const projectId = useProjects().selectedProjectId;
  const load = useCallback(
    (signal: AbortSignal) => {
      const reader: ProcessReader = {
        readItem: (item) => readProcessItem(item, signal),
        findLatestItems: (itemIds) => (projectId === null ? Promise.resolve(new Map()) : findLatestItems(projectId, itemIds, signal)),
      };
      return loadProcess(reference, reader);
    },
    [reference, projectId],
  );
  return useLoad(load);
}
