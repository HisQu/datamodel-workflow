import { describe, expect, it } from "vitest";
import type { CandidateView, ReviewMark, ReviewUnit } from "../../../api/content/curationApi";
import type { TermKind, TermLabel } from "../../../api/content/ontologyApi";
import type { CheckResult, DependentFinding, Review } from "../../../api/content/reviewDecoders";
import { reviewTermNames } from "../conflicts/conflictTermNames";
import i18n from "../../../i18n";
import { EX, fictionalReview } from "../state/reviewFixtures";
import { nextUnresolved, outlineRows, reviewOutline, unitName } from "./reviewOutline";

const TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>";
const LABEL = "<http://www.w3.org/2000/01/rdf-schema#label>";
const UNNAMED = "Without a label";

function termUnit(name: string, termKind: TermKind): ReviewUnit {
  return {
    key: `term:${EX}${name}`,
    kind: "term",
    digest: name,
    items: [{ kind: "ontology_module", itemId: "core" }],
    change: "added",
    term: `${EX}${name}`,
    termKind,
    addedTriples: [`<${EX}${name}> ${LABEL} "${name} label"@en .`],
    removedTriples: [],
    addedCount: 1,
    bulkRefusal: null,
    removedCount: 0,
  };
}

const UNITS: readonly ReviewUnit[] = [
  {
    key: "conversation",
    kind: "conversation",
    digest: "c",
    items: [],
    change: null,
    term: null,
    termKind: null,
    addedTriples: [],
    removedTriples: [],
    addedCount: 0,
    removedCount: 0,
    bulkRefusal: null,
  },
  termUnit("Abbey", "class"),
  termUnit("Monk", "class"),
  termUnit("livesIn", "object_property"),
  {
    key: "affected:example",
    kind: "affected",
    digest: "a",
    items: [],
    change: null,
    term: null,
    termKind: null,
    addedTriples: [],
    removedTriples: [],
    addedCount: 0,
    removedCount: 0,
    bulkRefusal: null,
  },
];

const ABBEY_CANDIDATE = {
  candidate: { term: `${EX}Abbey`, state: "open" },
  needsResolution: true,
} as unknown as CandidateView;

function inputs(marks: readonly ReviewMark[] = []) {
  return {
    review: fictionalReview(),
    units: UNITS,
    marks,
    candidates: [ABBEY_CANDIDATE],
    viewer: "ada",
    viewerCanEdit: true,
    language: "en",
    termNames: {},
    unnamedTerm: UNNAMED,
    t: i18n.getFixedT("en"),
  };
}

describe("reviewOutline", () => {
  it("groups units by kind and puts what needs me and conflicts first", () => {
    const groups = reviewOutline(inputs());
    expect(groups.map((group) => group.key)).toEqual(["conversation", "classes", "properties", "affected"]);
    const classes = groups.find((group) => group.key === "classes")?.rows.map((row) => row.name);
    // Monk has a conflict finding; both need me (I curate the core), Monk ranks higher.
    expect(classes).toEqual(["Monk label", "Abbey label"]);
  });

  // Spec: 14 Dec image check: after the merge, the outline still showed every section as waiting for the viewer.
  it("shows no section of a merged change set as waiting for the viewer", () => {
    const open = reviewOutline(inputs()).flatMap((group) => group.rows);
    expect(open.some((row) => row.needsMe)).toBe(true);
    const review = fictionalReview();
    const merged = { ...inputs(), review: { ...review, changeSet: { ...review.changeSet, state: "merged" as const } } };
    expect(
      reviewOutline(merged)
        .flatMap((group) => group.rows)
        .some((row) => row.needsMe),
    ).toBe(false);
  });

  it("filters to possible duplicates and by text, keeping the conversation", () => {
    expect(reviewOutline(inputs(), "duplicates").flatMap((group) => group.rows.map((row) => row.key))).toEqual([
      "conversation",
      `term:${EX}Abbey`,
    ]);
    expect(reviewOutline(inputs(), "all", "lives").flatMap((group) => group.rows.map((row) => row.key))).toEqual([
      "conversation",
      `term:${EX}livesIn`,
    ]);
  });

  // Spec: #180 and Johannes, 13 Nov 19:58 ("6. Yes": explicit bulk acceptance, an uncertain change stays unresolved).
  // "Uncertain" lists the changes module B's bulk rule leaves to be decided one by one; a bulk mark of the certain
  // rest leaves each of them open and counted.
  describe("uncertain changes", () => {
    const uncertain: readonly ReviewUnit[] = UNITS.map((unit) => {
      if (unit.key === `term:${EX}Abbey`) return { ...unit, bulkRefusal: "open_candidate" };
      if (unit.key === `term:${EX}Monk`) return { ...unit, bulkRefusal: "finding" };
      if (unit.kind === "affected") return { ...unit, bulkRefusal: "not_a_change" };
      return unit;
    });

    it("filters to the changes module B leaves out of a bulk decision, keeping the conversation", () => {
      const keys = reviewOutline({ ...inputs(), units: uncertain }, "uncertain").flatMap((group) =>
        group.rows.map((row) => row.key),
      );
      expect(keys).toEqual(["conversation", `term:${EX}Monk`, `term:${EX}Abbey`]);
    });

    it("keeps the uncertain changes unresolved once the certain rest is marked", () => {
      const certainMarked: ReviewMark = {
        reviewer: "ada",
        unitKey: `term:${EX}livesIn`,
        verdict: "ok",
        commentId: null,
        head: "h1",
        current: true,
        at: "t",
      };
      const rows = outlineRows({ ...inputs([certainMarked]), units: uncertain });
      // Abbey: its open proposal; Monk: unmarked, with its finding. livesIn is decided.
      expect(nextUnresolved(rows, null)).toBe(`term:${EX}Monk`);
    });
  });

  it("gives a term an accepted result relies on that result's level, so Next unresolved reaches it (#247)", () => {
    const review = fictionalReview();
    const check = review.conflictCheck;
    if (check === null) throw new Error("the fixture has a conflict check");
    const result: DependentFinding = {
      level: "conflict",
      module: "data",
      kind: "result",
      identifier: "thread#7",
      document: "doc@1",
      term: `${EX}livesIn`,
      termChangeKinds: ["removed"],
      renamedTo: null,
    };
    const withResult = { ...review, conflictCheck: { ...check, dependents: [result] } };
    const rows = outlineRows({ ...inputs(), review: withResult });
    expect(rows.find((row) => row.key === `term:${EX}livesIn`)?.level).toBe("conflict");
    expect(outlineRows(inputs()).find((row) => row.key === `term:${EX}livesIn`)?.level).toBeNull();
  });

  // Spec: #241: "Nächster offener" and the finding count count the same duplicates, those module B says need a resolution.
  it("counts no possible duplicate below module B's review threshold as open", () => {
    const below = { ...ABBEY_CANDIDATE, needsResolution: false } as CandidateView;
    const rows = outlineRows({ ...inputs(), candidates: [below] });
    expect(rows.find((row) => row.key === `term:${EX}Abbey`)?.candidatesToResolve).toBe(0);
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

/** What `unitName` reads: the review, the review's term names in `language` (the conflict check's and the data model's), the fallback. */
function named(review: Review, language: string, termNames = reviewTermNames(review.conflictCheck, null, language)) {
  return { review, language, termNames, unnamedTerm: UNNAMED, t: i18n.getFixedT(language) };
}

// R3-1: a term is named in the reader's language, from the conflict check or the added triples.
describe("unitName", () => {
  const monk: ReviewUnit = {
    ...termUnit("Monk", "class"),
    addedTriples: [`<${EX}Monk> ${LABEL} "Mönch"@de .`, `<${EX}Monk> ${LABEL} "Monk"@en .`],
  };
  const checked = (labels: readonly TermLabel[]) => {
    const review = fictionalReview();
    return {
      ...review,
      conflictCheck:
        review.conflictCheck === null ? null : { ...review.conflictCheck, termLabels: { [`${EX}Monk`]: labels } },
    };
  };

  it("takes the conflict check's label in the reader's language, then English", () => {
    const review = checked([
      { text: "Mönch", language: "de" },
      { text: "Monk", language: "en" },
    ]);
    expect(unitName(monk, named(review, "en"))).toBe("Monk");
    expect(unitName(monk, named(review, "de"))).toBe("Mönch");
    expect(unitName(monk, named(review, "fr"))).toBe("Monk");
  });

  it("reads the added triples' labels the same way when the check names none", () => {
    const review = checked([]);
    expect(unitName(monk, named(review, "en"))).toBe("Monk");
    expect(unitName(monk, named(review, "de"))).toBe("Mönch");
    // Sol S2: an added label is read by the one N-Triples parser, escapes included.
    const abbey: ReviewUnit = {
      ...termUnit("Abbey", "class"),
      addedTriples: [`<${EX}Abbey> ${LABEL} "Abtei \\"Nord\\""@de .`],
    };
    expect(unitName(abbey, named({ ...fictionalReview(), conflictCheck: null }, "de"))).toBe('Abtei "Nord"');
  });
});

// Usability round 4 (P1, P-F, his "raw iris"): "trigger_bearer" in the outline is a raw identifier. "Show labels;
// with no label, a readable fallback, never the local name."
describe("a term without a label in the conflict check", () => {
  const DEFINITION = "<http://www.w3.org/2004/02/skos/core#definition>";
  const PREFERRED = "<http://www.w3.org/2004/02/skos/core#prefLabel>";
  const removed = (triples: readonly string[]): ReviewUnit => ({
    ...termUnit("trigger_bearer", "individual"),
    change: "removed",
    addedTriples: [],
    removedTriples: [`<${EX}trigger_bearer> ${TYPE} <http://www.w3.org/2002/07/owl#NamedIndividual> .`, ...triples],
    addedCount: 0,
    removedCount: triples.length + 1,
  });
  const unchecked = { ...fictionalReview(), conflictCheck: null };

  // The orchestrator, 4 Nov: a project's terms can carry their labels in its pinned core modules, not in the change
  // set; the review's term names hold the data model's label at the change set's model version.
  it("is named by the data model's label the review's term names hold", () => {
    expect(unitName(removed([]), named(unchecked, "en", { [`${EX}trigger_bearer`]: "Holder trigger" }))).toBe(
      "Holder trigger",
    );
    // Else by a label among its removed triples, any label property.
    expect(
      unitName(removed([`<${EX}trigger_bearer> ${PREFERRED} "Pfründeninhaber"@de .`]), named(unchecked, "de")),
    ).toBe("Pfründeninhaber");
  });

  it("is named by the start of its definition, never its IRI's end", () => {
    const definition =
      "The trigger that names who holds the benefice before the petition, as the register's formulas give it.";
    const name = unitName(
      removed([`<${EX}trigger_bearer> ${DEFINITION} "${definition}"@en .`]),
      named(unchecked, "en"),
    );
    expect(name.startsWith("The trigger that names who holds the benefice")).toBe(true);
    expect(name.endsWith("…")).toBe(true);
    expect(name).not.toContain("trigger_bearer");
  });

  it("with neither, says it has no label", () => {
    expect(unitName(removed([]), named(unchecked, "en"))).toBe(UNNAMED);
  });
});

// Spec: #250 and the image check of 2 Dec (I1): "estimated value", a datatype property whose new domain is a union
// class, sat under Classes, read from its own changed lines. The group is the term's kind in the data model, as the
// server sends it, whatever the lines say.
it("groups a term by its kind in the data model, not by the types in its changed lines", () => {
  const widened: ReviewUnit = {
    ...termUnit("estimatedValue", "datatype_property"),
    addedTriples: [`_:union <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://www.w3.org/2002/07/owl#Class> .`],
  };
  const groups = reviewOutline({ ...inputs(), units: [widened] });

  expect(groups.find((group) => group.key === "properties")?.rows.map((row) => row.key)).toEqual([
    `term:${EX}estimatedValue`,
  ]);
  expect(groups.some((group) => group.key === "classes")).toBe(false);
});

// Spec: #353 row 23 and #300 row 4: "Look first at" names a failed check in the reader's language, as the checks list
// words it; a check no data words says its kind and status. A check of an item keeps the item's own name.
it.each([
  ["shapes", "de", "Die geprüften Daten entsprechen den Shapes nicht."],
  ["consistency", "en", "Contradictions found."],
  ["shape_terms", "de", /: Fehlgeschlagen$/],
])("names a failed check of kind %s in %s without the server's sentence", (kind, language, words) => {
  const review = fictionalReview();
  const failed = {
    checkId: "fictional-check",
    kind,
    title: null,
    status: "fail",
    summary: "English summary.",
    answer: null,
    consolidation: null,
    solutionCount: null,
    cannotRunReason: null,
    ruleSet: null,
  } as unknown as CheckResult;
  const checks = { results: [failed], processResults: [] } as unknown as Review["checks"];
  const unit = { key: "check:fictional-check", kind: "check", term: null } as unknown as ReviewUnit;
  expect(unitName(unit, named({ ...review, checks }, language))).toMatch(words);
});
