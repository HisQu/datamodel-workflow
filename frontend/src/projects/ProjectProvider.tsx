import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { listProjects, type ProjectSummary } from "../api/projectsApi";
import { useSession } from "../session/sessionContext";
import { isAllowed } from "../api/access/decisions";
import { sessionDecision } from "../session/sessionMachine";
import { useLoad } from "../shared/loading/useLoad";
import { rememberLastProject } from "./lastProject";
import { ProjectListContext, type ProjectListValue } from "./projectContext";

/**
 * Loads the projects the user can see, once for the window, and keeps the project last worked
 * in: the active tab's, `workedIn` (Q-37). Only administrators can open the DMW core (F62):
 * for anyone else it is never kept. Each page's own project comes from its tab
 * (`ProjectScopeProvider`).
 */
export default function ProjectProvider({ workedIn, children }: { workedIn: string | null; children: ReactNode }) {
  const { state: projects, reload: reloadProjects } = useLoad(listProjects);
  const administrator = isAllowed(sessionDecision(useSession().session, "manage_installation"));
  const mayChoose = useCallback((project: ProjectSummary) => !project.installationOwned || administrator, [administrator]);
  const [revisions, setRevisions] = useState<ReadonlyMap<string, number>>(new Map());

  const choosable = projects.status === "loaded" && workedIn !== null && projects.value.some((project) => project.projectId === workedIn && mayChoose(project));
  useEffect(() => { if (choosable && workedIn !== null) rememberLastProject(workedIn); }, [choosable, workedIn]);

  const decisionsRevision = useCallback((projectId: string) => revisions.get(projectId) ?? 0, [revisions]);
  const decisionsChanged = useCallback((projectId: string) => {
    setRevisions((current) => new Map(current).set(projectId, (current.get(projectId) ?? 0) + 1));
  }, []);

  const value = useMemo<ProjectListValue>(
    () => ({ projects, mayChoose, reloadProjects, decisionsRevision, decisionsChanged }),
    [projects, mayChoose, reloadProjects, decisionsRevision, decisionsChanged],
  );
  return <ProjectListContext.Provider value={value}>{children}</ProjectListContext.Provider>;
}
