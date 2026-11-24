import { useCallback, useMemo } from "react";
import { isAllowed } from "../api/access/decisions";
import { overviewDecision, type ProjectSummary } from "../api/projectsApi";
import { useLoad, type LoadHandle } from "../shared/loading/useLoad";
import { useProjectList } from "./projectContext";

/**
 * The projects where the person may start work, by each project's served decision on
 * `propose_change` (SOT-02): never DMW's own, which nobody may change (ADR-0037 D5). The
 * overviews are the window's shared reads, so a tab of that project reads none again.
 */
export function useWritableProjects(): LoadHandle<readonly ProjectSummary[]> {
  const { projects, readOverview, decisionsRevision, mayChoose } = useProjectList();
  const candidates = useMemo(
    () => (projects.status === "loaded" ? projects.value.filter((project) => !project.installationOwned && mayChoose(project)) : null),
    [projects, mayChoose],
  );
  const load = useCallback(async (signal: AbortSignal) => {
    if (candidates === null) return [];
    // A project whose overview can't be read (access ended meanwhile) is no destination; the others still are.
    const writable = await Promise.all(candidates.map(({ projectId }) => readOverview(projectId, decisionsRevision(projectId), signal)
      .then((overview) => isAllowed(overviewDecision(overview, "propose_change")), () => false)));
    return candidates.filter((_, index) => writable[index] === true);
  }, [candidates, readOverview, decisionsRevision]);
  const handle = useLoad(load);
  return projects.status === "loaded" ? handle : { ...handle, state: projects };
}
