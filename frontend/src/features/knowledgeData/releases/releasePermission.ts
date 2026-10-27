import type { PermittedAction } from "../../../api/permittedActions";
import { chosenProjectPermits, type ProjectContextValue } from "../../../projects/projectContext";

/**
 * The project action that lets someone make and publish releases (F17, built provisionally,
 * awaiting acceptance): the roles the project's rule `release_roles` names. Every place that
 * offers Release… or publishing asks for this one action; the server asks module A again when
 * the release step runs.
 */
export const RELEASE_ACTION: PermittedAction = "make_release";

/** The one check every release entry point and step view makes: the user may release in `projectId`. */
export function mayRelease(projects: ProjectContextValue, projectId: string): boolean {
  return projects.selectedProjectId === projectId && chosenProjectPermits(projects, RELEASE_ACTION);
}
