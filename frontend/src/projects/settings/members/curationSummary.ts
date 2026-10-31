import type { CuratorAssignment } from "../../../api/curatorsApi";

/** What one person or group curates, for one table cell (accounts.md ST-3: readable, no IDs). */
export interface CurationSummary {
  /** Kinds curated every item of, in the order the server lists the kinds. */
  readonly kindWide: readonly string[];
  /** Whether those are every kind there is. */
  readonly everyKind: boolean;
  /** How many single items are curated besides. */
  readonly singleItems: number;
}

/** The kinds the server says are curated, ordered as it lists the curatable kinds. */
export function curationSummary(kinds: readonly string[], singleItems: number, curatableKinds: readonly string[]): CurationSummary {
  const held = new Set(kinds);
  return {
    kindWide: [...curatableKinds.filter((kind) => held.has(kind)), ...kinds.filter((kind) => !curatableKinds.includes(kind)).sort()],
    everyKind: curatableKinds.length > 0 && curatableKinds.every((kind) => held.has(kind)),
    singleItems,
  };
}

/** The kinds a member curates every item of by their own assignments, for editing them. */
export function ownKindWide(assignments: readonly CuratorAssignment[], userId: string): readonly string[] {
  return assignments.filter((assignment) => assignment.userId === userId && assignment.itemId === null).map((assignment) => assignment.itemKind);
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
