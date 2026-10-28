import { useCallback } from "react";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import { loadProcess, type LoadedProcess } from "../../workflows/data/processCatalogue";
import { projectProcessReader } from "../../workflows/data/projectProcessReader";

/**
 * The Thread's Workflow with its steps, read once per Thread page: the steps panel, the
 * graph and the log name steps from it. `null` for a Thread without a Workflow. With
 * `contentCommit`, the Thread's bound content version, roles resolve as the run reads them
 * (F103); without it, at the latest version.
 */
export function useThreadProcess(workflow: string | null, projectId: string, contentCommit: string | null = null): LoadHandle<LoadedProcess | null> {
  const load = useCallback(
    (signal: AbortSignal) => (workflow === null ? Promise.resolve(null) : loadProcess(workflow, projectProcessReader(projectId, signal, contentCommit))),
    [workflow, projectId, contentCommit],
  );
  return useLoad(load);
}
