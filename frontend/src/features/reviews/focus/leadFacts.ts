import type { CheckResult, Review } from "../../../api/content/reviewDecoders";
import type { OutlineRow } from "../outline/reviewOutline";
import { findingUnits } from "../state/findingUnits";
import { servedAction } from "../state/decisionRules";
import { severityCounts, statusCounts } from "../checks/checkRollup";

/**
 * What a review leads with (Johannes, 14 Dec 14:20 to 14:26): the facts DMW itself can state about a change, from its
 * diff, its checks and the merge rule, and where the person needs to look. It states facts and what needs a look; it
 * judges no content. Pure.
 */
export interface ReviewLead {
  /** The changed terms, in the outline's order: the list the review leads with. */
  readonly terms: readonly OutlineRow[];
  /** The changed items that are no terms, such as a question or a prompt, in the outline's order. */
  readonly items: readonly OutlineRow[];
  /** Those whose meaning may have changed: anything but their labels and notes (reviews.md R-5). */
  readonly meaningChanged: readonly OutlineRow[];
  /** The places with an open finding, a failing check or a possible duplicate (`findingUnits`), the overview excepted. */
  readonly attention: readonly OutlineRow[];
  /** The checks of this version, and the warnings they list, which fail none (`checkRollup`); `null` before they ran. Nothing
   * says whether this change made a warning, so the lead says only how many there are. */
  readonly checks: {
    readonly total: number;
    /** Those that ran to the end and found problems (checks.md, Status). */
    readonly failed: readonly CheckResult[];
    /** Those that did not run, or not to the end: neither passed nor failed (checks.md, Status). */
    readonly couldNotRun: number;
    /** Questions with nothing to compare yet: neither passed nor failed (content.md D-10). */
    readonly notChecked: number;
    readonly warnings: number;
  } | null;
  /** What the merge waits for: nothing, another person's approval, a block, or a state that takes no merge. */
  readonly merge: "alone" | "needs_another" | "blocked" | "unavailable";
}

export function reviewLead(review: Review, rows: readonly OutlineRow[]): ReviewLead {
  // Each module's own term changes, classed by module B as the conflict check classes them (`term_changes.py`).
  const kinds = new Map<string, readonly string[]>();
  for (const change of review.items.flatMap((item) => item.triples?.termChanges ?? [])) {
    kinds.set(change.iri, [...(kinds.get(change.iri) ?? []), ...change.kinds]);
  }
  const terms = rows.filter((row) => row.unit.kind === "term");
  const { results: own = null, processResults, processGraphNotChecked } = review.checks ?? {};
  // A run that left the process graph out says so in its place: no check to count.
  const results = own === null ? null : [...own, ...(processGraphNotChecked ? [] : (processResults ?? []))];
  const counts = statusCounts(results ?? []);
  const refusal = servedAction(review, "merge")?.refusal;
  return {
    terms,
    items: rows.filter((row) => row.unit.kind === "item"),
    // A term no module classed counts as changed in meaning.
    meaningChanged: terms.filter((row) => {
      const changed = row.unit.term === null ? undefined : kinds.get(row.unit.term);
      return changed === undefined || changed.some((kind) => kind !== "label_changed");
    }),
    attention: findingUnits(review, rows).filter((row) => row.unit.kind !== "conversation"),
    checks:
      results === null
        ? null
        : {
            total: results.length,
            failed: results.filter((result) => result.status === "fail"),
            couldNotRun: counts.cannot_run,
            notChecked: counts.not_checked,
            warnings: severityCounts(results).bySeverity.warning,
          },
    merge:
      refusal === null
        ? "alone"
        : refusal === "approvals_missing"
          ? "needs_another"
          : refusal === "merge_blocked"
            ? "blocked"
            : "unavailable",
  };
}
