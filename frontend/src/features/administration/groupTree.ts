import type { Group } from "../../api/groupsApi";

export interface PlacedGroup<G extends Group = Group> {
  readonly group: G;
  /** How many groups it sits inside. */
  readonly depth: number;
}

/** The groups in tree order: each group, then the groups inside it, by name. */
export function groupTree<G extends Group>(groups: readonly G[]): PlacedGroup<G>[] {
  const known = new Set(groups.map((group) => group.groupId));
  const children = new Map<string | null, G[]>();
  for (const group of groups) {
    // A group whose parent is not listed shows at the top rather than not at all.
    const parent = group.parentId !== null && known.has(group.parentId) ? group.parentId : null;
    children.set(parent, [...(children.get(parent) ?? []), group]);
  }
  const placed: PlacedGroup<G>[] = [];
  const visit = (parent: string | null, depth: number) => {
    for (const group of [...(children.get(parent) ?? [])].sort((a, b) => a.name.localeCompare(b.name))) {
      if (placed.some((entry) => entry.group.groupId === group.groupId)) continue;
      placed.push({ group, depth });
      visit(group.groupId, depth + 1);
    }
  };
  visit(null, 0);
  return placed;
}

/** The group and every group inside it: where it may not move. */
export function insideOf(groupId: string, groups: readonly Group[]): ReadonlySet<string> {
  const found = new Set([groupId]);
  let grew = true;
  while (grew) {
    grew = false;
    for (const group of groups) {
      if (group.parentId !== null && found.has(group.parentId) && !found.has(group.groupId)) {
        found.add(group.groupId);
        grew = true;
      }
    }
  }
  return found;
}
