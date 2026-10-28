import type { CandidateView } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import type { OutlineRow } from "../outline/reviewOutline";

/**
 * What the page offers to decide in bulk (curation-ui.md CU-9), pure. The server checks
 * the same rules and refuses a selection with anything else; this only keeps the offer
 * honest, so the list a curator confirms is the list that runs.
 */

/**
 * Term and item units I curate and have not marked OK, with no finding above `info`, no
 * open candidate proposal, and no check of their items that failed or could not run; a
 * question that is not checked asks nothing of a reviewer.
 */
export function bulkMarkableRows(rows: readonly OutlineRow[], review: Review): readonly OutlineRow[] {
  const covered = new Set(review.summary.callerCovered.map((item) => item.itemId));
  const failing = new Set(
    [...(review.checks?.results ?? []), ...(review.checks?.processResults ?? [])]
      .filter((result) => result.status === "fail" || result.status === "cannot_run")
      .map((result) => result.checkId.split("@")[0] ?? result.checkId),
  );
  return rows.filter(
    (row) =>
      (row.unit.kind === "term" || row.unit.kind === "item") &&
      row.myMark !== "ok" &&
      row.openCandidates === 0 &&
      (row.level === null || row.level === "info") &&
      row.unit.items.some((item) => covered.has(item.itemId)) &&
      !row.unit.items.some((item) => failing.has(item.itemId)),
  );
}

/** Open proposals scored below the bulk threshold: probably no duplicates. */
export function bulkKeepableCandidates(candidates: readonly CandidateView[], threshold: number): readonly CandidateView[] {
  return candidates.filter((view) => view.candidate.state === "open" && view.candidate.scores.total < threshold);
}
