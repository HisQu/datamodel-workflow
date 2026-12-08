import type { Review } from "../../../api/content/reviewDecoders";
import type { OutlineRow } from "../outline/reviewOutline";

/**
 * Where each open finding the one confirmation covers (module B's `open_findings`) is shown and cleared (#241): a failing
 * or unrunnable check at its check's unit, a conflict at every unit the outline marks "Conflict" (a term and each item
 * that relies on it, by `unitLevel`, so the bar names what the outline marks), an open possible duplicate at its
 * term's unit. A question that checks nothing, a missing run, or a finding no unit shows, at the overview, which
 * lists every check and conflict. Each unit once, in the outline's order. Pure.
 */
export function findingUnits(review: Review, rows: readonly OutlineRow[]): readonly OutlineRow[] {
  const open = review.openFindings;
  const keys = new Set<string>();
  const overview = rows.find((row) => row.unit.kind === "conversation");
  const add = (row: OutlineRow | undefined) => {
    const shown = row ?? overview;
    if (shown !== undefined) keys.add(shown.key);
  };
  const byKey = (key: string) => rows.find((row) => row.key === key);
  for (const checkId of [...open.failingCheckIds, ...open.notRunnableCheckIds]) add(byKey(`check:${checkId}`));
  // A question that checks nothing has no check unit (only failing and unrunnable ones do): its result is the overview's.
  if (open.uncheckedQuestionIds.length > 0) add(undefined);
  if (open.conflictFindingCount > 0) {
    const marked = rows.filter((row) => row.level === "conflict" && row.unit.kind !== "conversation");
    if (marked.length === 0) add(undefined);
    marked.forEach(add);
  }
  if (open.openCandidateCount > 0) {
    const withCandidates = rows.filter((row) => row.candidatesToResolve > 0);
    if (withCandidates.length === 0) add(undefined);
    withCandidates.forEach(add);
  }
  if (open.checkRunMissing || open.conflictCheckMissing) add(undefined);
  return rows.filter((row) => keys.has(row.key));
}
