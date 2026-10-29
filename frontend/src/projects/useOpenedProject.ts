import { useEffect } from "react";
import { useProjects } from "./projectContext";

/**
 * Opening a page that belongs to one project makes it the chosen one, so the project menu
 * names the project whose page shows (a project's settings, a Thread). Once per opened
 * project, so a later choice from the project menu stays; `null` while the page's project is
 * unknown. A project the user may not choose counts as no choice (`ProjectProvider`).
 */
export function useOpenedProject(projectId: string | null): void {
  const { selectProject } = useProjects();
  useEffect(() => {
    if (projectId !== null) selectProject(projectId);
  }, [projectId, selectProject]);
}
