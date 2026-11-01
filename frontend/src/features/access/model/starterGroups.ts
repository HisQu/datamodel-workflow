import type { SystemGroup } from "../../../api/access/accessModel";
import type { ProjectRole } from "../../../api/projectsApi";

/**
 * The project's starter group each former role maps to (accounts.md GS-5, `ROLE_PRESETS`), for
 * invitations made before groups carried them: accepting one joins its role's starter group,
 * which the server doesn't name among its groups. Goes once the server names it, or once no such
 * invitation is pending any more.
 */
export const STARTER_GROUP_OF_ROLE: Readonly<Record<ProjectRole, SystemGroup>> = {
  reader: "readers",
  contributor: "contributors",
  project_administrator: "project_administrators",
};
