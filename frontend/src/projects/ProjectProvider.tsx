import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { listProjects, readProject, type ProjectOverview, type ProjectSummary } from "../api/projectsApi";
import { useSession } from "../session/sessionContext";
import { isAllowed } from "../api/access/decisions";
import { sessionDecision } from "../session/sessionMachine";
import { SharedReads } from "../shared/loading/sharedReads";
import { useLoad, type LoadState } from "../shared/loading/useLoad";
import { readLastProject, rememberLastProject } from "./lastProject";
import { ProjectListContext, type ProjectListValue } from "./projectContext";

/** Overviews kept for the window: the open tabs' projects and a few before. */
const OVERVIEWS = 16;

/**
 * Loads the projects the user can see, once for the window, and keeps the project last worked
 * in: the active tab's, `workedIn` (Q-37). Only administrators can open the DMW core (F62),
 * and it is never kept: it is read-only, so no new tab starts there (IM-PROJECTS, 24 Nov). Each page's own project comes from its tab
 * (`ProjectScopeProvider`); every scope of one project shares its overview's read, and a
 * project the server refused leaves the list for all of them.
 */
export default function ProjectProvider({
  workedIn,
  onKept,
  children,
}: {
  workedIn: string | null;
  onKept?: (projectId: string) => void;
  children: ReactNode;
}) {
  const { state: listed, reload } = useLoad(listProjects);
  const administrator = isAllowed(sessionDecision(useSession().session, "manage_installation"));
  const mayChoose = useCallback(
    (project: ProjectSummary) => !project.installationOwned || administrator,
    [administrator],
  );
  const [revisions, setRevisions] = useState<ReadonlyMap<string, number>>(new Map());
  const [refused, setRefused] = useState<ReadonlySet<string>>(new Set());
  const [overviews] = useState(() => new SharedReads<ProjectOverview>(OVERVIEWS));

  const projects = useMemo<LoadState<readonly ProjectSummary[]>>(
    () =>
      listed.status !== "loaded" || refused.size === 0
        ? listed
        : { status: "loaded", value: listed.value.filter(({ projectId }) => !refused.has(projectId)) },
    [listed, refused],
  );
  const projectRefused = useCallback((projectId: string) => {
    setRefused((current) => (current.has(projectId) ? current : new Set(current).add(projectId)));
  }, []);
  // The server's list is the verdict again once read again.
  const reloadProjects = useCallback(() => {
    setRefused(new Set());
    reload();
  }, [reload]);
  const readOverview = useCallback(
    (projectId: string, revision: number, signal: AbortSignal) =>
      overviews.read(`${projectId}#${String(revision)}`, (read) => readProject(projectId, read), signal),
    [overviews],
  );

  // The saved default counts only once the list confirms it (IM-PROJECTS, 24 Nov): one naming DMW's own
  // project or a project gone is dropped, as if none was saved; until the list loads, the workspace has none.
  useEffect(() => {
    if (projects.status !== "loaded") return;
    const saved = readLastProject();
    if (saved !== null && isWorkPlace(projects.value, saved)) onKept?.(saved);
    else if (saved !== null) rememberLastProject(null);
  }, [projects, onKept]);

  const choosable = projects.status === "loaded" && workedIn !== null && isWorkPlace(projects.value, workedIn);
  useEffect(() => {
    if (!choosable) return;
    rememberLastProject(workedIn);
    onKept?.(workedIn);
  }, [choosable, workedIn, onKept]);

  const decisionsRevision = useCallback((projectId: string) => revisions.get(projectId) ?? 0, [revisions]);
  const decisionsChanged = useCallback((projectId: string) => {
    setRevisions((current) => new Map(current).set(projectId, (current.get(projectId) ?? 0) + 1));
  }, []);

  const value = useMemo<ProjectListValue>(
    () => ({ projects, projectRefused, readOverview, mayChoose, reloadProjects, decisionsRevision, decisionsChanged }),
    [projects, projectRefused, readOverview, mayChoose, reloadProjects, decisionsRevision, decisionsChanged],
  );
  return <ProjectListContext.Provider value={value}>{children}</ProjectListContext.Provider>;
}

/** A project work may open in without asking: listed, and not DMW's own, which is read-only. */
function isWorkPlace(projects: readonly ProjectSummary[], projectId: string): boolean {
  return projects.some((project) => project.projectId === projectId && !project.installationOwned);
}
