import { useCallback } from "react";
import { useProjects } from "../../../projects/projectContext";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import { loadProcess, type LoadedProcess } from "./processCatalogue";
import { projectProcessReader } from "./projectProcessReader";

/**
 * A Workflow version and everything the view can open from it. Floating artifact reads
 * resolve to the latest version in the chosen project; without one they stay unresolved.
 */
export function useProcess(reference: string): LoadHandle<LoadedProcess> {
  const projectId = useProjects().selectedProjectId;
  const load = useCallback((signal: AbortSignal) => loadProcess(reference, projectProcessReader(projectId, signal)), [reference, projectId]);
  return useLoad(load);
}
