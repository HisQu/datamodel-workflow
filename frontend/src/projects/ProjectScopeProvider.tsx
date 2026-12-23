import { useCallback, useEffect, useRef, type ReactNode } from "react";
import { refusalOfProblem, type AccessRefusal, type Decision } from "../api/access/decisions";
import type { ProjectOverview, ProjectSummary } from "../api/projectsApi";
import { useLoad, type LoadState } from "../shared/loading/useLoad";
import { isProjectRefusal, type ProjectAnswer } from "./projectBelief";
import { ProjectContext, useProjectList, type ProjectContextValue } from "./projectContext";

const noProject = (): Promise<null> => Promise.resolve(null);

/** Whether the person can open project `projectId`: `unknown` while the window has no answer about it. */
export type ProjectReach = "unknown" | "open" | "outOfReach";

interface ProjectScopeProviderProps {
  /** The project its address names (Q-37), or `null` outside every project. */
  readonly projectId: string | null;
  /** What shows instead of `children` when the person can't open the project (anymore); `null` shows `children` all the same. */
  readonly outOfReach: ((why: OutOfReachAnswer) => ReactNode) | null;
  readonly children: ReactNode;
}

/**
 * What the server has said about a project out of reach: `reading` while its answer is awaited; then the refusal
 * of the project's read, `null` where it carries none (the project is gone, or it is the DMW core).
 */
export type OutOfReachAnswer =
  { readonly reading: true } | { readonly reading: false; readonly refusal: Refusal | null };
type Refusal = Decision<AccessRefusal>;

/**
 * The pages below are in project `projectId` (Q-37): what `useProjects` gives them, and what
 * the user may do there. A project the person can't see, or the DMW core for anyone but an
 * administrator (F62), shows `outOfReach` instead, so no page asks it for anything.
 */
export default function ProjectScopeProvider({ projectId, outOfReach, children }: ProjectScopeProviderProps) {
  const list = useProjectList();
  const { projects, mayChoose, reloadProjects, decisionsRevision, decisionsChanged, readOverview, projectVisited } =
    list;
  const revision = projectId === null ? 0 : decisionsRevision(projectId);
  // The revision a read starts on is the project's own now, also right after the scope moved to another project;
  // kept in a ref so a new revision reads again while the current stays shown (`refresh`), not from nothing.
  const revisionOf = useRef(decisionsRevision);
  useEffect(() => {
    revisionOf.current = decisionsRevision;
  }, [decisionsRevision]);
  // One read for every scope of the project in the window (the top bar's and its tabs').
  const loadProject = useCallback(
    (signal: AbortSignal): Promise<ProjectOverview | null> =>
      projectId === null ? noProject() : readOverview(projectId, revisionOf.current(projectId), signal),
    [projectId, readOverview],
  );
  const { state, refresh } = useLoad(loadProject);
  useEffect(() => {
    if (projectId !== null) projectVisited(projectId);
  }, [projectId, projectVisited]);
  // The window's verdict, never this scope's own answer: another read may have said something newer.
  const known = projectId === null ? null : list.believed(projectId);
  const reach = projectReach(known, projectId, mayChoose);
  const answer = outOfReachAnswer(known, state, projectId);
  // Who may do what changed in this project, here or in another tab, or the window's verdict on it turned: read it
  // again, keeping the current meanwhile.
  // A move to another project reads that project already, at its own revision.
  const seen = useRef({ projectId, revision });
  useEffect(() => {
    const was = seen.current;
    seen.current = { projectId, revision };
    if (was.projectId === projectId && was.revision !== revision) refresh();
  }, [projectId, revision, refresh]);

  const refreshSelectedProject = useCallback(() => {
    if (projectId !== null) decisionsChanged(projectId);
  }, [projectId, decisionsChanged]);
  const value: ProjectContextValue = {
    projects,
    selectedProjectId: projectId,
    selectedProject: projectId === null ? null : shownOverview(state, reach),
    mayChoose,
    reloadProjects,
    refreshSelectedProject,
  };

  return (
    <ProjectContext.Provider value={value}>
      {reach === "outOfReach" && outOfReach !== null ? outOfReach(answer) : children}
    </ProjectContext.Provider>
  );
}

/**
 * The overview a page may read: none while the project is out of reach, nor this scope's own refusal while the window
 * believes the project open (a newer read is on its way, `ProjectProvider`).
 */
function shownOverview(
  state: LoadState<ProjectOverview | null>,
  reach: ProjectReach,
): ProjectContextValue["selectedProject"] {
  if (reach === "outOfReach" || (state.status === "failed" && isProjectRefusal(state.error)))
    return { status: "loading" };
  if (state.status !== "loaded") return state;
  return state.value === null ? null : { status: "loaded", value: state.value };
}

/** Whether the person can open `projectId`, by the window's newest answer about it: `unknown` while it has none. */
function projectReach(
  known: ProjectAnswer | null,
  projectId: string | null,
  mayChoose: (project: ProjectSummary) => boolean,
): ProjectReach {
  if (projectId === null) return "open";
  if (known === null) return "unknown";
  return known.kind === "open" && mayChoose(known.summary) ? "open" : "outOfReach";
}

/**
 * What a page out of reach may say (GS-8): the server's refusal the window holds; else this scope's own refusal, or
 * that it is still reading; else nothing to ask for (the project is gone, or the DMW core).
 */
function outOfReachAnswer(
  known: ProjectAnswer | null,
  state: LoadState<ProjectOverview | null>,
  projectId: string | null,
): OutOfReachAnswer {
  const refused = known?.kind === "refused" && known.error !== null ? known.error : null;
  if (refused === null && state.status === "loading") return { reading: true };
  const error = refused ?? (state.status === "failed" ? state.error : null);
  // The project this scope asked about is the one a refusal of its read may be asked for in.
  return {
    reading: false,
    refusal:
      projectId !== null && error?.kind === "problem" ? refusalOfProblem(error.problem.details, projectId) : null,
  };
}
