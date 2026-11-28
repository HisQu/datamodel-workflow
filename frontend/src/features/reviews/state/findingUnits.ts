import type { Review } from "../../../api/content/reviewDecoders";
import type { OutlineRow } from "../outline/reviewOutline";

/**
 * Where each open finding the decision bar counts (`blockingCount`) is shown and cleared (#241): a failing or
 * unrunnable check at its check's unit, a question that checks nothing at its question's unit, a conflict at its
 * term's or item's unit, an open possible duplicate at its term's unit. A missing run, or a finding no unit shows,
 * at the overview, which lists every check and conflict. Each unit once, in the outline's order. Pure.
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
  for (const checkId of open.uncheckedQuestionIds) {
    // A question's check is named by the question's version reference.
    const itemId = checkId.split("@")[0] ?? checkId;
    add(rows.find((row) => row.unit.kind === "item" && row.unit.key === `item:${itemId}`));
  }
  if (open.conflictFindingCount > 0) {
    const conflicts = (review.conflictCheck?.findings ?? []).filter((finding) => finding.level === "conflict");
    if (conflicts.length === 0) add(undefined);
    for (const finding of conflicts) {
      const itemId = finding.item?.itemId;
      add(
        (finding.term === null ? undefined : rows.find((row) => row.unit.term === finding.term)) ??
          (itemId === undefined ? undefined : (byKey(`item:${itemId}`) ?? byKey(`affected:${itemId}`))),
      );
    }
  }
  if (open.openCandidateCount > 0) {
    const withCandidates = rows.filter((row) => row.openCandidates > 0);
    if (withCandidates.length === 0) add(undefined);
    withCandidates.forEach(add);
  }
  if (open.checkRunMissing || open.conflictCheckMissing) add(undefined);
  return rows.filter((row) => keys.has(row.key));
}
