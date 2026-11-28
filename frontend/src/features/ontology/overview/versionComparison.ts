import type { ListedProjectItem } from "../../../api/content/authoring/processAuthoringApi";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import type { ChangeKind } from "../../../ui/styles/changeStyles";

/**
 * What one model version holds against the version before it (issue #247), from the two
 * versions' records alone: an item whose exact version differs changed, one only in the newer
 * version was added, one only in the older was removed. Pure, so the overview only renders.
 */

export interface Compared<T> {
  readonly change: ChangeKind;
  /** The newer version's; for a removed one, the older's. */
  readonly current: T;
  /** The older version's; `null` for an added one or without a version before. */
  readonly previous: T | null;
}

interface Versioned {
  readonly itemId: string;
  readonly reference: string;
}

/** Every entry of `current` with its change, then the removed ones; `previous` `null`: none before. */
export function compareVersions<T extends Versioned>(current: readonly T[], previous: readonly T[] | null): readonly Compared<T>[] {
  if (previous === null) return current.map((entry) => ({ change: "unchanged", current: entry, previous: null }));
  const before = new Map(previous.map((entry) => [entry.itemId, entry]));
  const now = new Set(current.map((entry) => entry.itemId));
  return [
    ...current.map((entry): Compared<T> => {
      const old = before.get(entry.itemId) ?? null;
      return { change: old === null ? "added" : old.reference === entry.reference ? "unchanged" : "changed", current: entry, previous: old };
    }),
    ...previous.filter((entry) => !now.has(entry.itemId)).map((entry): Compared<T> => ({ change: "removed", current: entry, previous: entry })),
  ];
}

/** The items that changed, by kind, then name; modules are compared on their own. */
export function changedItems(current: readonly ListedProjectItem[], previous: readonly ListedProjectItem[]): readonly Compared<ListedProjectItem>[] {
  return [...compareVersions(current, previous)]
    .filter((compared) => compared.change !== "unchanged" && compared.current.kind !== "ontology_module")
    .sort((a, b) => a.current.kind.localeCompare(b.current.kind) || a.current.name.localeCompare(b.current.name));
}

/** The version's items by kind, in the listing's order of kinds; modules are listed on their own. */
export function itemsByKind(items: readonly ListedProjectItem[]): readonly (readonly [string, readonly ListedProjectItem[]])[] {
  const kinds = new Map<string, ListedProjectItem[]>();
  for (const item of items) {
    if (item.kind === "ontology_module") continue;
    kinds.set(item.kind, [...(kinds.get(item.kind) ?? []), item]);
  }
  return [...kinds];
}

/** Whether a module's release or pin moved, which a changed module shows as "old → new". */
export function releaseMoved(compared: Compared<OntologyModule>): boolean {
  return compared.previous !== null && compared.previous.release !== compared.current.release;
}
