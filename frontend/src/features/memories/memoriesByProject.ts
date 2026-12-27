import type { ProjectSummary } from "../../api/projectsApi";
import type { Memory } from "../../api/threads/memoriesApi";

export interface ProjectMemories {
  readonly project: ProjectSummary;
  readonly memories: readonly Memory[];
}

/**
 * A person's memories under the projects they belong to: `first`'s on top, then in the order of
 * `projects`, the window's list. A project the list lacks is not shown, whatever the memories'
 * read said, as on every other screen; one without memories takes no room.
 */
export function memoriesByProject(
  memories: readonly Memory[],
  projects: readonly ProjectSummary[],
  first: string | null,
): readonly ProjectMemories[] {
  const onTop = projects.filter(({ projectId }) => projectId === first);
  const others = projects.filter(({ projectId }) => projectId !== first);
  return [...onTop, ...others]
    .map((project) => ({ project, memories: memories.filter(({ projectId }) => projectId === project.projectId) }))
    .filter((group) => group.memories.length > 0);
}
