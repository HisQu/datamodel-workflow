import { describe, expect, it } from "vitest";
import type { ReviewUnit } from "../../../api/content/curationApi";
import type { TermChange } from "../../../api/content/conflictCheckDecoders";
import type { CheckResult, ItemChange } from "../../../api/content/reviewDecoders";
import type { OutlineRow } from "../outline/reviewOutline";
import { EX, fictionalReview, servedActions } from "../state/reviewFixtures";
import { reviewLead } from "./leadFacts";

function termRow(name: string): OutlineRow {
  const key = `term:${EX}${name}`;
  const unit: ReviewUnit = {
    key,
    kind: "term",
    digest: key,
    items: [],
    change: "changed",
    term: `${EX}${name}`,
    termKind: null,
    addedTriples: [],
    removedTriples: [],
    addedCount: 0,
    removedCount: 0,
    bulkRefusal: null,
  };
  return {
    key,
    unit,
    group: "terms",
    name,
    level: null,
    candidatesToResolve: 0,
    myMark: null,
    markedBy: [],
    needsMe: true,
  };
}

/** A module whose own change classes the terms as given (module B's `term_changes` per module). */
function moduleChanging(termChanges: readonly TermChange[]): ItemChange {
  const [item] = fictionalReview().items;
  if (item === undefined) throw new Error("the fictional review changes an item");
  return {
    ...item,
    triples: { added: [], removed: [], addedCount: 0, removedCount: 0, touchedTerms: [], termChanges },
  };
}

const ROWS = [termRow("Monk"), termRow("Abbey"), termRow("Prior")];

describe("reviewLead (14 Dec: what changed, and where to look)", () => {
  it("counts a term whose labels or notes alone changed as no change of meaning", () => {
    const review = fictionalReview({
      items: [
        moduleChanging([
          { iri: `${EX}Monk`, kinds: ["label_changed"], labels: [] },
          { iri: `${EX}Abbey`, kinds: ["label_changed", "hierarchy_changed"], labels: [] },
        ]),
      ],
    });

    const lead = reviewLead(review, ROWS);

    expect(lead.terms.map((row) => row.name)).toEqual(["Monk", "Abbey", "Prior"]);
    // Abbey's superclass changed beside its label; Prior no module classed, so it is not taken for wording.
    expect(lead.meaningChanged.map((row) => row.name)).toEqual(["Abbey", "Prior"]);
  });

  it("says whether the person may merge alone, from module B's served merge", () => {
    expect(reviewLead(fictionalReview({ actions: servedActions({ merge: null }) }), ROWS).merge).toBe("alone");
    expect(reviewLead(fictionalReview({ actions: servedActions({ merge: "approvals_missing" }) }), ROWS).merge).toBe(
      "needs_another",
    );
    expect(reviewLead(fictionalReview({ actions: servedActions({ merge: "merge_blocked" }) }), ROWS).merge).toBe(
      "blocked",
    );
  });

  // Spec: the 14 Dec image check (N1): "All 30 checks passed" stood above a chip saying "Pass · 6 warnings". The lead
  // counts the warnings the passing checks list; no finding says whether this change made it, so it says no more.
  it("counts the warnings that passing checks list", () => {
    const shapes: CheckResult = {
      checkId: "shapes",
      kind: "shapes",
      status: "pass",
      title: null,
      summary: "Fictional shapes.",
      cannotRunReason: null,
      solutionCount: null,
      findings: [
        { message: "A fictional smell.", severity: "warning" },
        { message: "Another.", severity: "warning" },
        { message: "A note.", severity: "info" },
      ],
      findingCount: 3,
      ruleSet: null,
      consolidation: null,
      answer: null,
    };
    const review = fictionalReview({
      checks: { checkRunId: "run", status: "pass", results: [shapes], processResults: null },
    });

    expect(reviewLead(review, ROWS).checks).toEqual({
      total: 1,
      failed: [],
      couldNotRun: 0,
      notChecked: 0,
      warnings: 2,
    });
  });
});
