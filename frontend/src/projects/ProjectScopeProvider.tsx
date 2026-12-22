import { useCallback, useEffect, useEffectEvent, useMemo, useRef, type ReactNode } from "react";
import { refusalOfProblem, type AccessRefusal, type Decision } from "../api/access/decisions";
import type { ProjectOverview } from "../api/projectsApi";
import { isProblemWithCode } from "../errors/uiError";
import { useLoad } from "../shared/loading/useLoad";
import { ProjectContext, useProjectList, type ProjectContextValue } from "./projectContext";

const noProject = (): Promise<null> => Promise.resolve(null);

/** Whether the person can open project `projectId`: `unknown` while the list loads. */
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
  const { projects, mayChoose, reloadProjects, decisionsRevision, decisionsChanged, projectRefused, readOverview } =
    list;
  const revision = projectId === null ? 0 : decisionsRevision(projectId);
  const seenRevision = useRef(revision);
  // One read for every scope of the project in the window (the top bar's and its tabs').
  const loadProject = useCallback(
    (signal: AbortSignal): Promise<ProjectOverview | null> =>
      projectId === null ? noProject() : readOverview(projectId, seenRevision.current, signal),
    [projectId, readOverview],
  );
  const { state, refresh } = useLoad(loadProject);
  // The server's own answer wins over a list read before access ended: the project is gone, or no longer the person's.
  const refused =
    state.status === "failed" &&
    (isProblemWithCode(state.error, "resource_not_found") || isProblemWithCode(state.error, "permission_denied"));
  const reach = refused ? "outOfReach" : projectReach(list, projectId);
  // The project this scope asked about is the one a refusal of its read may be asked for in (GS-8).
  const answer: OutOfReachAnswer =
    state.status === "loading"
      ? { reading: true }
      : {
          reading: false,
          refusal:
            projectId !== null && state.status === "failed" && state.error.kind === "problem"
              ? refusalOfProblem(state.error.problem.details, projectId)
              : null,
        };
  // The window's one verdict: no chip, title or chooser names it any longer.
  useEffect(() => {
    if (refused && projectId !== null) projectRefused(projectId);
  }, [refused, projectId, projectRefused]);
  // The server let the person read a project the window's list doesn't show (refused before, or access granted
  // since the list was read): the list is read again, the window's one verdict (a grant reopens the project, PB-1).
  const listMissing = useEffectEvent(
    (readable: string) =>
      projects.status === "loaded" && !projects.value.some((project) => project.projectId === readable),
  );
  useEffect(() => {
    if (state.status === "loaded" && state.value !== null && listMissing(state.value.project.projectId))
      reloadProjects();
  }, [state, reloadProjects]);
  // Who may do what changed in this project, here or in another tab: read it again, keeping the current meanwhile.
  useEffect(() => {
    if (revision === seenRevision.current) return;
    seenRevision.current = revision;
    refresh();
  }, [revision, refresh]);

  const refreshSelectedProject = useCallback(() => {
    if (projectId !== null) decisionsChanged(projectId);
  }, [projectId, decisionsChanged]);
  const value = useMemo<ProjectContextValue>(() => {
    let selectedProject: ProjectContextValue["selectedProject"] = null;
    if (projectId !== null) {
      selectedProject =
        state.status !== "loaded" ? state : state.value === null ? null : { status: "loaded", value: state.value };
    }
    return {
      projects,
      selectedProjectId: projectId,
      selectedProject,
      mayChoose,
      reloadProjects,
      refreshSelectedProject,
    };
  }, [projects, projectId, state, mayChoose, reloadProjects, refreshSelectedProject]);

  return (
    <ProjectContext.Provider value={value}>
      {reach === "outOfReach" && outOfReach !== null ? outOfReach(answer) : children}
    </ProjectContext.Provider>
  );
}

/** Whether the person can open `projectId`, by the projects they can see. */
function projectReach(
  list: Pick<ReturnType<typeof useProjectList>, "projects" | "mayChoose">,
  projectId: string | null,
): ProjectReach {
  if (projectId === null) return "open";
  if (list.projects.status !== "loaded") return "unknown";
  return list.projects.value.some((project) => project.projectId === projectId && list.mayChoose(project))
    ? "open"
    : "outOfReach";
}
