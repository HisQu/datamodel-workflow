import type { TermChange } from "../../../api/content/conflictCheckDecoders";

/** What a module's change did to a term, in the review's words (P-E: `reviews.curation.changes`). */
export type TermStatus = "added" | "changed" | "removed";

export const TERM_STATUSES: readonly TermStatus[] = ["added", "changed", "removed"];

/** A renamed term is removed under its old address; its new one comes as added. */
export function termStatus(change: TermChange): TermStatus {
  if (change.kinds.includes("added")) return "added";
  if (change.kinds.includes("removed")) return "removed";
  return "changed";
}

/**
 * An ontology module's change by term, as the server judged it (`module_term_changes`, the one owner): each term's
 * status by IRI, how many terms have each, and the removed ones, which the head's tree can't show.
 */
export function moduleTermChanges(changes: readonly TermChange[]): {
  readonly statuses: ReadonlyMap<string, TermStatus>;
  readonly counts: Readonly<Record<TermStatus, number>>;
  readonly removed: readonly TermChange[];
} {
  const statuses = new Map(changes.map((change) => [change.iri, termStatus(change)] as const));
  const counts: Record<TermStatus, number> = { added: 0, changed: 0, removed: 0 };
  for (const status of statuses.values()) counts[status] += 1;
  return { statuses, counts, removed: changes.filter((change) => statuses.get(change.iri) === "removed") };
}
