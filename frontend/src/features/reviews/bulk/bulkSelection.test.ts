import { describe, expect, it } from "vitest";
import type { CandidateView, ReviewUnit } from "../../../api/content/curationApi";
import { outlineRows } from "../outline/reviewOutline";
import { EX, fictionalReview } from "../state/reviewFixtures";
import { bulkKeepableCandidates, bulkMarkableRows } from "./bulkSelection";

function term(name: string, itemId = "core"): ReviewUnit {
  return {
    key: `term:${EX}${name}`,
    kind: "term",
    digest: name,
    items: [{ kind: "ontology_module", itemId }],
    change: "added",
    term: `${EX}${name}`,
    addedTriples: [],
    removedTriples: [],
    addedCount: 1,
    removedCount: 0,
  };
}

function candidate(name: string, total: number, state: "open" | "resolved" = "open"): CandidateView {
  return { candidate: { candidateId: name, term: `${EX}${name}`, state, scores: { total } } } as unknown as CandidateView;
}

describe("bulk decisions", () => {
  it("offers only units I curate with nothing open about them", () => {
    // Monk has a conflict finding (fixture), Abbey a possible duplicate, Grange's module fails a check.
    const units = [term("Abbey"), term("Monk"), term("Priory"), term("Grange", "shapes"), { ...term("Cell"), kind: "affected" as const }];
    const review = fictionalReview({
      checks: { checkRunId: "run", status: "fail", results: [{ checkId: "shapes@b", kind: "shacl", status: "fail", title: null, summary: "", findingMessages: [], findingCount: 1, ruleSet: null }], processResults: null },
      summary: { coverage: [], uncovered: [], callerCovered: [{ kind: "ontology_module", itemId: "core" }, { kind: "shapes", itemId: "shapes" }], callerCanMerge: false },
    });
    const rows = outlineRows({ review, units, marks: [], candidates: [candidate("Abbey", 0.3)], viewer: "ada", viewerCanEdit: true, language: "en" });

    expect(bulkMarkableRows(rows, review).map((row) => row.key)).toEqual([`term:${EX}Priory`]);
  });

  it("keeps only open proposals below the threshold", () => {
    const views = [candidate("Abbey", 0.3), candidate("Priory", 0.5), candidate("Grange", 0.2, "resolved")];

    expect(bulkKeepableCandidates(views, 0.5).map((view) => view.candidate.candidateId)).toEqual(["Abbey"]);
  });
});
