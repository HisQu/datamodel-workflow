import type { CuratorAssignment } from "../../../api/curatorsApi";

/** What one member curates, for one table cell (accounts.md ST-3: readable, no IDs). */
export interface CurationSummary {
  /** Kinds they curate every item of, in the order the server lists the kinds. */
  readonly kindWide: readonly string[];
  /** Whether those are every kind there is. */
  readonly everyKind: boolean;
  /** How many single items they curate besides. */
  readonly singleItems: number;
}

export function curationSummary(assignments: readonly CuratorAssignment[], userId: string, curatableKinds: readonly string[]): CurationSummary {
  const own = assignments.filter((assignment) => assignment.userId === userId);
  const kinds = new Set(own.filter((assignment) => assignment.itemId === null).map((assignment) => assignment.itemKind));
  const ordered = [...curatableKinds.filter((kind) => kinds.has(kind)), ...[...kinds].filter((kind) => !curatableKinds.includes(kind)).sort()];
  return {
    kindWide: ordered,
    everyKind: curatableKinds.every((kind) => kinds.has(kind)),
    singleItems: own.filter((assignment) => assignment.itemId !== null).length,
  };
}

/** The kind-wide assignments to add and remove so that a member curates exactly `wanted`. */
export function curationChanges(
  assignments: readonly CuratorAssignment[],
  userId: string,
  wanted: ReadonlySet<string>,
): { readonly add: readonly string[]; readonly remove: readonly CuratorAssignment[] } {
  const kindWide = assignments.filter((assignment) => assignment.userId === userId && assignment.itemId === null);
  const held = new Set(kindWide.map((assignment) => assignment.itemKind));
  return {
    add: [...wanted].filter((kind) => !held.has(kind)),
    remove: kindWide.filter((assignment) => !wanted.has(assignment.itemKind)),
  };
}
