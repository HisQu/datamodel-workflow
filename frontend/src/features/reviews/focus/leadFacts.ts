import type { CheckResult, Review } from "../../../api/content/reviewDecoders";
import type { OutlineRow } from "../outline/reviewOutline";
import { findingUnits } from "../state/findingUnits";
import { servedAction } from "../state/decisionRules";

/**
 * What a review leads with (Johannes, 14 Dec 14:20 to 14:26): the facts DMW itself can state about a change, from its
 * diff, its checks and the merge rule, and where the person needs to look. It states facts and what needs a look; it
 * judges no content. Pure.
 */
export interface ReviewLead {
  /** The changed terms, in the outline's order: the list the review leads with. */
  readonly terms: readonly OutlineRow[];
  /** Those whose meaning may have changed: anything but their labels and notes (reviews.md R-5). */
  readonly meaningChanged: readonly OutlineRow[];
  /** The places with an open finding, a failing check or a possible duplicate (`findingUnits`), the overview excepted. */
  readonly attention: readonly OutlineRow[];
  /** The checks of this version; `null` before they ran. */
  readonly checks: { readonly total: number; readonly failed: readonly CheckResult[] } | null;
  /** What the merge waits for: nothing, another person's approval, a block, or a state that takes no merge. */
  readonly merge: "alone" | "needs_another" | "blocked" | "unavailable";
}

const FAILED_STATUSES: ReadonlySet<CheckResult["status"]> = new Set<CheckResult["status"]>(["fail", "cannot_run"]);

export function reviewLead(review: Review, rows: readonly OutlineRow[]): ReviewLead {
  // Each module's own term changes, classed by module B as the conflict check classes them (`term_changes.py`).
  const kinds = new Map<string, readonly string[]>();
  for (const change of review.items.flatMap((item) => item.triples?.termChanges ?? [])) {
    kinds.set(change.iri, [...(kinds.get(change.iri) ?? []), ...change.kinds]);
  }
  const terms = rows.filter((row) => row.unit.kind === "term");
  const results = review.checks === null ? null : [...review.checks.results, ...(review.checks.processResults ?? [])];
  const refusal = servedAction(review, "merge")?.refusal;
  return {
    terms,
    // A term no module classed counts as changed in meaning.
    meaningChanged: terms.filter((row) => {
      const changed = row.unit.term === null ? undefined : kinds.get(row.unit.term);
      return changed === undefined || changed.some((kind) => kind !== "label_changed");
    }),
    attention: findingUnits(review, rows).filter((row) => row.unit.kind !== "conversation"),
    checks: results === null ? null : { total: results.length, failed: results.filter((result) => FAILED_STATUSES.has(result.status)) },
    merge: refusal === null ? "alone" : refusal === "approvals_missing" ? "needs_another" : refusal === "merge_blocked" ? "blocked" : "unavailable",
  };
}
