import { useMemo } from "react";
import type { Review } from "../../../api/content/reviewDecoders";
import { useTermCardsByCommit } from "../../ontology";
import type { CheckedTerms } from "./CheckFindingView";
import { isRdfNode, splitByCheck, type CheckSplit } from "./checkFindings";

/**
 * What a review's check results need wherever they show, the overview and a check's own pane alike: B's split
 * against the base (R-3) and the head's term cards, read only where a finding names a node.
 */
export function useReviewChecks(review: Review): { split: ReadonlyMap<string, CheckSplit>; terms: CheckedTerms } {
  const checks = review.checks;
  const split = useMemo(() => splitByCheck(review.mergeBlocks.shapeViolations), [review.mergeBlocks.shapeViolations]);
  const focused = [...(checks?.results ?? []), ...(checks?.processResults ?? [])].some((result) =>
    result.findings.some((finding) => isRdfNode(finding.focus)),
  );
  const cards = useTermCardsByCommit(review.changeSet.projectId, focused ? [review.head] : []).get(review.head) ?? null;
  return { split, terms: { commit: review.head, cards } };
}
