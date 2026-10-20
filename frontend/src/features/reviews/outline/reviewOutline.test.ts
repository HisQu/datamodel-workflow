import { describe, expect, it } from "vitest";
import type { CandidateView, ReviewMark, ReviewUnit } from "../../../api/content/curationApi";
import { EX, fictionalReview } from "../state/reviewFixtures";
import { nextUnresolved, openDecisionCount, outlineRows, reviewOutline } from "./reviewOutline";

const TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>";
const LABEL = "<http://www.w3.org/2000/01/rdf-schema#label>";

function termUnit(name: string, type: string): ReviewUnit {
  return {
    key: `term:${EX}${name}`,
    kind: "term",
    digest: name,
    items: [{ kind: "ontology_module", itemId: "core" }],
    change: "added",
    term: `${EX}${name}`,
    addedTriples: [`<${EX}${name}> ${TYPE} <http://www.w3.org/2002/07/owl#${type}> .`, `<${EX}${name}> ${LABEL} "${name} label"@en .`],
    removedTriples: [],
    addedCount: 2,
    removedCount: 0,
  };
}

const UNITS: readonly ReviewUnit[] = [
  { key: "conversation", kind: "conversation", digest: "c", items: [], change: null, term: null, addedTriples: [], removedTriples: [], addedCount: 0, removedCount: 0 },
  termUnit("Abbey", "Class"),
  termUnit("Monk", "Class"),
  termUnit("livesIn", "ObjectProperty"),
  { key: "affected:example", kind: "affected", digest: "a", items: [], change: null, term: null, addedTriples: [], removedTriples: [], addedCount: 0, removedCount: 0 },
];

const ABBEY_CANDIDATE = {
  candidate: { term: `${EX}Abbey`, state: "open" },
} as unknown as CandidateView;

function inputs(marks: readonly ReviewMark[] = []) {
  return { review: fictionalReview(), units: UNITS, marks, candidates: [ABBEY_CANDIDATE], viewer: "ada", viewerCanEdit: true };
}

describe("reviewOutline", () => {
  it("groups units by kind and puts what needs me and conflicts first", () => {
    const groups = reviewOutline(inputs());
    expect(groups.map((group) => group.key)).toEqual(["conversation", "classes", "properties", "affected"]);
    const classes = groups.find((group) => group.key === "classes")?.rows.map((row) => row.name);
    // Monk has a conflict finding; both need me (I curate the core), Monk ranks higher.
    expect(classes).toEqual(["Monk label", "Abbey label"]);
  });

  it("filters to possible duplicates and by text, keeping the conversation", () => {
    expect(reviewOutline(inputs(), "duplicates").flatMap((group) => group.rows.map((row) => row.key))).toEqual(["conversation", `term:${EX}Abbey`]);
    expect(reviewOutline(inputs(), "all", "lives").flatMap((group) => group.rows.map((row) => row.key))).toEqual(["conversation", `term:${EX}livesIn`]);
  });

  it("counts open decisions as v1 did: open proposals and my unmarked units", () => {
    const mark: ReviewMark = { reviewer: "ada", unitKey: `term:${EX}Monk`, verdict: "ok", commentId: null, head: "h1", current: true, at: "t" };
    const rows = outlineRows(inputs([mark]));
    expect(rows.find((row) => row.key === `term:${EX}Monk`)?.needsMe).toBe(false);
    // Abbey: 1 proposal; livesIn: unmarked.
    expect(openDecisionCount(rows)).toBe(2);
  });

  it("steps to the next unresolved unit and wraps round", () => {
    const rows = outlineRows(inputs());
    const first = nextUnresolved(rows, null);
    expect(first).toBe(`term:${EX}Monk`);
    const keys = new Set<string>();
    let current = first;
    for (let step = 0; step < 5; step += 1) {
      keys.add(current ?? "");
      current = nextUnresolved(rows, current);
    }
    expect(keys.has(`term:${EX}livesIn`)).toBe(true);
    expect(nextUnresolved([], null)).toBeNull();
  });
});
