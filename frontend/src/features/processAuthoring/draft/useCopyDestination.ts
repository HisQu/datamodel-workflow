import { useCallback, useContext } from "react";
import { ProjectContext } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { isOwnItem, type ItemTarget } from "./itemEdits";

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

/**
 * The project a draft of `target` is saved into as a copy, as `itemEditAt` saves it: a draft the
 * person chose to derive (F33), a copy in this project; otherwise one of an item the project
 * doesn't hold, `unheldIn` (`useCopyDestination`). A new item, and an edit of the project's own,
 * is no copy (review of E3 round 2, P3).
 */
export function targetCopyDestination(target: ItemTarget, projectName: string | undefined, unheldIn: string | null): string | null {
  if (target.base === null) return null;
  return target.derivation?.chosen === true ? (projectName ?? null) : unheldIn;
}
