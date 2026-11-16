import type { ListedGroup } from "../../../api/access/accessModel";

/**
 * The group a person added or let in joins unless someone chooses another (IM-PROJECTS
 * Permissions, F133: "a default group for new users, invitations that carry a preset role";
 * accounts.md GS-5, "Default group when adding people"): the project's Contributors; where it
 * is not offered, the least powerful group offered, the lowest in the list's order. Never the
 * most powerful by default. `offered` runs in the list's order, the most powerful first.
 */
export function defaultGroupForNewMembers(offered: readonly ListedGroup[]): ListedGroup | undefined {
  return offered.find((group) => group.system === "contributors") ?? offered.at(-1);
}
