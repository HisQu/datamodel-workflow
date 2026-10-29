import { useMemo } from "react";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useThreadPreparation } from "./useThreadPreparation";

/**
 * Whether a new Thread can start in the chosen project: yes, not known until the project has
 * loaded, or why not. The DMW core is read-only for now by its own project data (F107);
 * anywhere else a role needs the server's start permission, `propose_change`.
 */
export type NewThreadStatus = "may" | "checking" | "coreReadOnly" | "notPermitted";

export interface NewThread {
  readonly status: NewThreadStatus;
  /** Opens the Thread view in preparation, where the Workflow is chosen (WA-11, F110). */
  readonly start: () => void;
}

/**
 * The one entry for a new Thread of the chosen project (F107, F110): the sidebar's New Thread
 * and the Threads area's empty state both start here and both say why when it can't. The core
 * is read-only because it is the installation's own project (`installationOwned`, ADR-0037 D5),
 * not because of a role.
 */
export function useNewThread(projectId: string | null): NewThread {
  const projects = useProjects();
  const preparation = useThreadPreparation();
  const chosen = projects.selectedProject;
  const status: NewThreadStatus =
    projectId === null || chosen?.status !== "loaded"
      ? "checking"
      : chosen.value.project.installationOwned
        ? "coreReadOnly"
        : chosenProjectPermits(projects, "propose_change")
          ? "may"
          : "notPermitted";
  return useMemo(
    () => ({
      status,
      start: () => {
        if (projectId !== null) preparation.prepare({ kind: "run", projectId, returnTo: null, workflow: null, entries: [], corpusVersion: null });
      },
    }),
    [status, projectId, preparation],
  );
}
