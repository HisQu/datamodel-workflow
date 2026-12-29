import i18n from "../../../i18n";
import { describe, expect, it } from "vitest";
import type { BulkRefusal, CandidateView, ReviewUnit } from "../../../api/content/curationApi";
import { outlineRows } from "../outline/reviewOutline";
import { EX, fictionalReview } from "../state/reviewFixtures";
import { bulkKeepableCandidates, bulkMarkableRows, openAmong } from "./bulkSelection";

function term(name: string, bulkRefusal: BulkRefusal | null = null, itemId = "core"): ReviewUnit {
  return {
    key: `term:${EX}${name}`,
    kind: "term",
    digest: name,
    items: [{ kind: "ontology_module", itemId }],
    change: "added",
    term: `${EX}${name}`,
    termKind: "class",
    addedTriples: [],
    removedTriples: [],
    addedCount: 1,
    removedCount: 0,
    bulkRefusal,
  };
}

function candidate(name: string, total: number, state: "open" | "resolved" = "open"): CandidateView {
  return {
    candidate: { candidateId: name, term: `${EX}${name}`, state, scores: { total } },
  } as unknown as CandidateView;
}

describe("bulk decisions", () => {
  // Spec: SOT-02 slice 1c: module B serves each unit's bulk eligibility; the web adds only my own filters (items I
  // curate, my mark). CU-9 as changed on 16 Dec: a change with something open is offered too, to confirm first; what is
  // no change never is. Abbey's open possible duplicate counts as open whether the proposals have loaded or not.
  it.each<[string, readonly CandidateView[]]>([
    ["loaded", [candidate("Abbey", 0.3)]],
    ["still loading", []],
  ])("offers every change B allows that I curate, the open ones to confirm, proposals %s", (_, candidates) => {
    const units = [
      term("Abbey", "open_candidate"),
      term("Monk", "finding"),
      term("Priory"),
      term("Grange", null, "elsewhere"),
      { ...term("Cell", "not_a_change"), kind: "affected" as const },
    ];
    const review = fictionalReview({
      summary: {
        coverage: [],
        uncovered: [],
        callerCurates: [{ kind: "ontology_module", itemId: "core" }],
        callerCovered: [],
        callerOwnWork: [],
      },
    });
    const rows = outlineRows({
      review,
      units,
      marks: [],
      candidates,
      viewer: "ada",
      viewerCanEdit: true,
      language: "en",
      termNames: {},
      unnamedTerm: "Without a label",
      t: i18n.getFixedT("en"),
    });

    const markable = bulkMarkableRows(rows, review);
    expect(markable.map((row) => row.key)).toEqual([`term:${EX}Abbey`, `term:${EX}Monk`, `term:${EX}Priory`]);
    expect(openAmong(markable).map((row) => row.key)).toEqual([`term:${EX}Abbey`, `term:${EX}Monk`]);
  });

  it("keeps only open proposals below the threshold", () => {
    const views = [candidate("Abbey", 0.3), candidate("Priory", 0.5), candidate("Grange", 0.2, "resolved")];

    expect(bulkKeepableCandidates(views, 0.5).map((view) => view.candidate.candidateId)).toEqual(["Abbey"]);
  });
});
