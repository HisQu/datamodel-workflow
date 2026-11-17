import type { ListedGroup } from "../../../api/access/accessModel";

/**
 * The group the project's new members join (Johannes, 17 Nov 09:07: "join links being reader by
 * default makese sense b4 any adjustments"; F133, "a default group for new users"): the group its
 * rule `new_member_group` names; its Readers until the project chooses one, and again once the
 * chosen group is gone. `groups` is the project's list.
 */
export function newMemberGroupId(groups: readonly ListedGroup[], setting: string | null): string | undefined {
  const chosen = setting === null ? undefined : groups.find((group) => group.groupId === setting);
  return (chosen ?? groups.find((group) => group.system === "readers"))?.groupId;
}

/**
 * The group a person added or let in joins unless someone chooses another (accounts.md GS-5,
 * "Default group when adding people"): `asked`, the project's new-member group or the group a
 * link is made from ("you create them from within a group most of the times"), where it is
 * offered; else the least powerful group offered, the lowest in the list's order. Never the most
 * powerful by default. `offered` runs in the list's order, the most powerful first.
 */
export function defaultGroupForNewMembers(offered: readonly ListedGroup[], asked: string | undefined): ListedGroup | undefined {
  return offered.find((group) => group.groupId === asked) ?? offered.at(-1);
}
