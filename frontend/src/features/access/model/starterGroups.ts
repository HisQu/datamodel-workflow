import type { SystemGroup } from "../../../api/access/accessModel";
import type { ProjectRole } from "../../../api/projectsApi";

/**
 * The project's starter group each former role maps to (accounts.md GS-5, `ROLE_PRESETS`):
 * the rule `new_member_role` is shown as "Default group when adding people", and an
 * invitation's role puts the person into this group when accepted. Goes once the rule names
 * a group itself.
 */
export const STARTER_GROUP_OF_ROLE: Readonly<Record<ProjectRole, SystemGroup>> = {
  reader: "readers",
  contributor: "contributors",
  project_administrator: "project_administrators",
};
