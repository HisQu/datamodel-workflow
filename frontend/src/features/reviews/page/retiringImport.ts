import type { Review } from "../../../api/content/reviewDecoders";

/** The import step's inputs (`import-the-upstream-version`): the version line, and the items to retire, one ID per line. */
const VERSION_INPUT = "version";
const RETIRE_INPUT = "retire";

export interface RetiringImport {
  /** The import Run's input values. */
  readonly inputs: Readonly<Record<string, string>>;
  /** The items it retires, by name. */
  readonly names: readonly string[];
}

/**
 * The import that resolves an upstream import an inconsistency blocks (R-3): the same repository and the branch or tag its
 * pins follow, else the commit it imported, with the contradicting items an import may retire. `null` where the change
 * imports nothing or none of them may be retired. Pure.
 */
export function retiringImport(review: Review): RetiringImport | null {
  const update = review.moduleUpdates[0];
  const retired = review.mergeBlocks.contradictingItems.filter((entry) => entry.retiredByAnImport);
  if (update === undefined || retired.length === 0) return null;
  return {
    inputs: { [VERSION_INPUT]: `${update.repository} ${update.ref ?? update.newCommit}`, [RETIRE_INPUT]: retired.map((entry) => entry.item.itemId).join("\n") },
    names: retired.map((entry) => entry.item.name),
  };
}
