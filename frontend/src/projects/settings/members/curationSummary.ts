import type { CuratorAssignment } from "../../../api/curatorsApi";
import { CURATABLE_ITEM_KINDS } from "../itemKindNames";

/** What one member curates, for one table cell (accounts.md ST-3: readable, no IDs). */
export interface CurationSummary {
  /** Kinds they curate every item of, in the settings page's order. */
  readonly kindWide: readonly string[];
  /** Whether those are every kind there is. */
  readonly everyKind: boolean;
  /** How many single items they curate besides. */
  readonly singleItems: number;
}

export function curationSummary(assignments: readonly CuratorAssignment[], userId: string): CurationSummary {
  const own = assignments.filter((assignment) => assignment.userId === userId);
  const kinds = new Set(own.filter((assignment) => assignment.itemId === null).map((assignment) => assignment.itemKind));
  const known: readonly string[] = CURATABLE_ITEM_KINDS;
  const ordered = [...known.filter((kind) => kinds.has(kind)), ...[...kinds].filter((kind) => !known.includes(kind)).sort()];
  return {
    kindWide: ordered,
    everyKind: known.every((kind) => kinds.has(kind)),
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
