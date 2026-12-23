import { createContext, useContext } from "react";
import { decisionOn, unlisted, type AccessRefusal, type Decision } from "../api/access/decisions";
import type { PermittedAction } from "../api/permittedActions";
import type { ProjectOverview, ProjectSummary } from "../api/projectsApi";
import type { LoadState } from "../shared/loading/useLoad";
import type { ProjectAnswer } from "./projectBelief";

/** The projects the person can see, and the window's one verdict on each (`ProjectProvider`). */
export interface ProjectListValue {
  /**
   * The projects believed open, derived from the window's belief, never a list's raw answer: without one refused
   * since, with one opened since by a newer overview (`projectBelief`). No chip, title or chooser names any other.
   */
  readonly projects: LoadState<readonly ProjectSummary[]>;
  /** The newest answer about `projectId` (open, or refused), or `null` while the window has none. */
  readonly believed: (projectId: string) => ProjectAnswer | null;
  /** `projectId`'s overview at decisions revision `revision`, one read for every scope of it in the window. */
  readonly readOverview: (projectId: string, revision: number, signal: AbortSignal) => Promise<ProjectOverview>;
  /** A scope opened `projectId` (a person's visit): one list read may follow while only an overview shows it. */
  readonly projectVisited: (projectId: string) => void;
  /** Whether a visible project can be opened: the DMW core only for administrators (F62). */
  readonly mayChoose: (project: ProjectSummary) => boolean;
  readonly reloadProjects: () => void;
  /** How often who may do what in `projectId` changed: each scope of it reads its decisions again. */
  readonly decisionsRevision: (projectId: string) => number;
  /** Who may do what in `projectId` changed: every page in it reads its decisions again. */
  readonly decisionsChanged: (projectId: string) => void;
}

export const ProjectListContext = createContext<ProjectListValue | null>(null);

export function useProjectList(): ProjectListValue {
  const value = useContext(ProjectListContext);
  if (value === null) {
    throw new Error("useProjectList must be used inside ProjectProvider.");
  }
  return value;
}

/**
 * The project a page is in. Corpora and all other content belong to one project. A page in a
 * work tab is in the project its tab's address names (Q-37); the top bar is in the active
 * tab's. `ProjectScopeProvider` gives it; nothing here chooses a project.
 */
export interface ProjectContextValue {
  /** The projects the user can see: the window's, believed open. */
  readonly projects: LoadState<readonly ProjectSummary[]>;
  /** `null` outside every project (the profile, the projects list). */
  readonly selectedProjectId: string | null;
  /** The project and what the user may do in it, while the window believes it open; `null` outside every project. */
  readonly selectedProject: LoadState<ProjectOverview> | null;
  /** Whether a visible project can be opened: the DMW core only for administrators (F62). */
  readonly mayChoose: (project: ProjectSummary) => boolean;
  readonly reloadProjects: () => void;
  /** Reads the project's permitted actions again, keeping the current ones meanwhile, after a
   * change to roles, groups or rules; every page in the project follows. */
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

/** The name of `projectId` as the person's projects list it; `undefined` until that is read, and where no list is (a form shown alone). */
export function useProjectName(projectId: string): string | undefined {
  const projects = useContext(ProjectContext)?.projects;
  return projects?.status === "loaded"
    ? projects.value.find((project) => project.projectId === projectId)?.name
    : undefined;
}

/** The user's decision on `action` in the page's project (SOT-02); until it has loaded, nothing is offered. */
export function chosenProjectDecision(context: ProjectContextValue, action: PermittedAction): Decision<AccessRefusal> {
  const chosen = context.selectedProject;
  return chosen?.status === "loaded"
    ? decisionOn(chosen.value.decisions, action, chosen.value.project.projectId)
    : unlisted(context.selectedProjectId);
}

/** The user's decision on `action` in `projectId`, which a view in another project may show: known for the
 * page's own project only, so in any other it isn't offered. */
export function projectDecision(
  context: ProjectContextValue,
  projectId: string,
  action: PermittedAction,
): Decision<AccessRefusal> {
  return servedProjectDecision(context, projectId, action) ?? unlisted(projectId);
}

/** The same, or `null` while it isn't known: the page's project still loading, or another project's. A control
 * that is offered until refused waits on `null` rather than reading it as a refusal. */
export function servedProjectDecision(
  context: ProjectContextValue,
  projectId: string,
  action: PermittedAction,
): Decision<AccessRefusal> | null {
  const chosen = context.selectedProject;
  return context.selectedProjectId === projectId && chosen?.status === "loaded"
    ? decisionOn(chosen.value.decisions, action, projectId)
    : null;
}
