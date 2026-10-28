import { createContext, useContext } from "react";
import type { PermittedAction } from "../api/permittedActions";
import type { ProjectOverview, ProjectSummary } from "../api/projectsApi";
import type { LoadState } from "../shared/loading/useLoad";

/** Where the chosen project is kept in the browser. */
export const SELECTED_PROJECT_STORAGE_KEY = "dmw.selectedProject";

/**
 * The project the user works in. Corpora and all other content belong to one project. The
 * choice is kept in the browser, not in addresses (Q-37 is open).
 */
export interface ProjectContextValue {
  /** The projects the user can see. */
  readonly projects: LoadState<readonly ProjectSummary[]>;
  /** `null` while no project is chosen (or the chosen one is not visible any more). */
  readonly selectedProjectId: string | null;
  /** The chosen project and what the user may do in it; `null` while none is chosen. */
  readonly selectedProject: LoadState<ProjectOverview> | null;
  readonly selectProject: (projectId: string) => void;
  readonly reloadProjects: () => void;
  /** Reads the chosen project's permitted actions again, keeping the current ones meanwhile,
   * after a change to roles, groups or rules. */
  readonly refreshSelectedProject: () => void;
}

export const ProjectContext = createContext<ProjectContextValue | null>(null);

export function useProjects(): ProjectContextValue {
  const value = useContext(ProjectContext);
  if (value === null) {
    throw new Error("useProjects must be used inside ProjectProvider.");
  }
  return value;
}

/** Whether a project can be chosen: the DMW core only by administrators (F62). */
export function mayChooseProject(project: ProjectSummary, administrator: boolean): boolean {
  return !project.installationOwned || administrator;
}

/** Whether the user may take `action` in the chosen project, once it has loaded. */
export function chosenProjectPermits(context: ProjectContextValue, action: PermittedAction): boolean {
  return context.selectedProject?.status === "loaded" && context.selectedProject.value.permittedActions.has(action);
}
