import { useProjectList } from "./projectContext";

/**
 * `projectId`, or `null` while the window believes it refused (WA-15) or the person may not open it, as the DMW core
 * for anyone but an administrator: what a view outside the project's own pages may tell or read of it.
 */
export function useOpenableProject(projectId: string | null): string | null {
  const { believed, mayChoose } = useProjectList();
  const known = projectId === null ? null : believed(projectId);
  return known !== null && (known.kind === "refused" || !mayChoose(known.summary)) ? null : projectId;
}
