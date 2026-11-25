import { useCallback, useContext } from "react";
import { ProjectContext } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { isOwnItem } from "./itemEdits";

/** The name of `projectId` as the person's projects list it; `undefined` until that is read, and where no list is (a form shown alone). */
export function useProjectName(projectId: string): string | undefined {
  const projects = useContext(ProjectContext)?.projects;
  return projects?.status === "loaded" ? projects.value.find((project) => project.projectId === projectId)?.name : undefined;
}

/**
 * The project a change to `reference` becomes a copy in, by name, where the project doesn't hold
 * the item, such as one of the DMW library (IM-PROJECTS, 24 Nov; audit E3); `null` for the
 * project's own item, for a new one, and while that is read. The save decides by the same rule
 * (`itemEditAt`), so what the form says is what it does.
 */
export function useCopyDestination(projectId: string, reference: string | null): string | null {
  const name = useProjectName(projectId);
  const load = useCallback((signal: AbortSignal) => (reference === null ? Promise.resolve(true) : isOwnItem(projectId, reference, signal)), [projectId, reference]);
  const { state } = useLoad(load);
  return state.status === "loaded" && !state.value ? (name ?? null) : null;
}
