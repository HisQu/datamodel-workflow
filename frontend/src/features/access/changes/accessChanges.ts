import type { TFunction } from "i18next";
import { addGroupMember, changeGroup, excludeGroup, includeGroup, removeGroupMember, reorderGroups, setGroupGrants } from "../../../api/access/accessApi";
import type { Grant, GrantOverride, Permission } from "../../../api/access/accessModel";
import { overridesSwitchOnServerKeys, permissionsOf, switchesOnServerKeys } from "../model/grantSets";
import type { AccessChange } from "./useAccessChanges";

/**
 * The changes the access screens make, each with what it says once done and its inverse for
 * Undo (redesign R3-2 "Saving"). The server checks each one again.
 */

interface Named {
  readonly groupId: string;
  /** As the screen names it. */
  readonly name: string;
}

/** A group's whole set from `before` to `after`. */
export function grantsChange(t: TFunction, group: Named, before: readonly Grant[], after: readonly Grant[]): AccessChange {
  const make = (from: readonly Grant[], to: readonly Grant[], inverse: AccessChange | null): AccessChange => ({
    done: grantsDone(t, group.name, from, to),
    reasonTitle: switchesOnServerKeys(from, to) ? t("access.reason.serverKeys", { group: group.name }) : null,
    apply: (reason) => setGroupGrants(group.groupId, to, reason),
    inverse,
  });
  return make(before, after, make(after, before, null));
}

/** What an included installation group switches on or off in a project. */
export function overridesChange(t: TFunction, projectId: string, group: Named, before: readonly GrantOverride[], after: readonly GrantOverride[]): AccessChange {
  const make = (from: readonly GrantOverride[], to: readonly GrantOverride[], inverse: AccessChange | null): AccessChange => ({
    done: t("access.done.overrides", { group: group.name }),
    reasonTitle: overridesSwitchOnServerKeys(from, to) ? t("access.reason.serverKeysHere", { group: group.name }) : null,
    apply: (reason) => includeGroup(projectId, group.groupId, to, reason),
    inverse,
  });
  return make(before, after, make(after, before, null));
}

/** Includes an installation group in the project, as the installation sets it. */
export function inclusionChange(t: TFunction, projectId: string, group: Named): AccessChange {
  return {
    done: t("access.done.included", { group: group.name }),
    reasonTitle: null,
    apply: () => includeGroup(projectId, group.groupId, [], null),
    inverse: { done: t("access.done.excluded", { group: group.name }), reasonTitle: null, apply: () => excludeGroup(projectId, group.groupId), inverse: null },
  };
}

/** Stops including an installation group; Undo includes it again with what it switched here. */
export function exclusionChange(t: TFunction, projectId: string, group: Named, overrides: readonly GrantOverride[]): AccessChange {
  return {
    done: t("access.done.excluded", { group: group.name }),
    reasonTitle: null,
    apply: () => excludeGroup(projectId, group.groupId),
    inverse: {
      done: t("access.done.included", { group: group.name }),
      reasonTitle: overridesSwitchOnServerKeys([], overrides) ? t("access.reason.serverKeysHere", { group: group.name }) : null,
      apply: (reason) => includeGroup(projectId, group.groupId, overrides, reason),
      inverse: null,
    },
  };
}

export function memberAdded(t: TFunction, group: Named, person: { readonly userId: string; readonly name: string }): AccessChange {
  const added = t("access.done.memberAdded", { name: person.name, group: group.name });
  const removed = t("access.done.memberRemoved", { name: person.name, group: group.name });
  return {
    done: added,
    reasonTitle: null,
    apply: () => addGroupMember(group.groupId, person.userId),
    inverse: { done: removed, reasonTitle: null, apply: () => removeGroupMember(group.groupId, person.userId), inverse: null },
  };
}

export function memberRemoved(t: TFunction, group: Named, person: { readonly userId: string; readonly name: string }): AccessChange {
  const added = t("access.done.memberAdded", { name: person.name, group: group.name });
  const removed = t("access.done.memberRemoved", { name: person.name, group: group.name });
  return {
    done: removed,
    reasonTitle: null,
    apply: () => removeGroupMember(group.groupId, person.userId),
    inverse: { done: added, reasonTitle: null, apply: () => addGroupMember(group.groupId, person.userId), inverse: null },
  };
}

/** A new order of the scope's list; Undo writes the old one against the revision this one made. */
export function orderChange(t: TFunction, projectId: string | null, moved: Named, before: readonly string[], after: readonly string[], revision: number): AccessChange {
  let revisionAfter = revision;
  return {
    done: t("access.done.moved", { group: moved.name }),
    reasonTitle: null,
    apply: async () => { revisionAfter = await reorderGroups(projectId, after, revision); },
    inverse: {
      done: t("access.done.moved", { group: moved.name }),
      reasonTitle: null,
      apply: async () => { await reorderGroups(projectId, before, revisionAfter); },
      inverse: null,
    },
  };
}

/** A new name, or for an installation group a new place inside another. */
export function groupChange(t: TFunction, group: Named & { readonly parentId: string | null }, name: string, parentId: string | null): AccessChange {
  return {
    done: t("access.done.changed", { group: name }),
    reasonTitle: null,
    apply: () => changeGroup(group.groupId, name, parentId),
    inverse: { done: t("access.done.changed", { group: group.name }), reasonTitle: null, apply: () => changeGroup(group.groupId, group.name, group.parentId), inverse: null },
  };
}

/** "Contributors can now: Make and publish releases." for one permission switched; otherwise a general line. */
function grantsDone(t: TFunction, group: string, before: readonly Grant[], after: readonly Grant[]): string {
  const had = new Set(permissionsOf(before));
  const has = new Set(permissionsOf(after));
  const gained = [...has].filter((permission) => !had.has(permission));
  const lost = [...had].filter((permission) => !has.has(permission));
  const label = (permission: Permission) => t(`access.permissions.${permission}`);
  const [on] = gained;
  const [off] = lost;
  if (on !== undefined && gained.length === 1 && lost.length === 0) return t("access.done.grantOn", { group, permission: label(on) });
  if (off !== undefined && lost.length === 1 && gained.length === 0) return t("access.done.grantOff", { group, permission: label(off) });
  return t("access.done.grants", { group });
}
