import { describe, expect, it } from "vitest";
import type { ConflictFinding, Review } from "../../../api/content/reviewDecoders";
import { plainTriple } from "../diff/plainTriples";
import {
  INITIAL_REVIEW_PAGE_STATE,
  blockingCount,
  mergeReady,
  nextOpenItemId,
  openItemIds,
  reviewPageReducer,
} from "./reviewPageState";

const EX = "http://example.invalid/fictional#";

function finding(itemId: string, level: ConflictFinding["level"]): ConflictFinding {
  return {
    level,
    kind: "term_used",
    item: { kind: "few_shot_example", itemId, name: `Example ${itemId}`, reference: `${itemId}@b` },
    term: `${EX}Monk`,
    termChangeKinds: ["removed"],
    renamedTo: null,
    via: null,
    checkId: null,
  };
}

function review(overrides: Partial<Review> = {}): Review {
  return {
    changeSet: {
      changeSetId: "cs",
      projectId: "p",
      title: "Rename monks",
      state: "open",
      openedBy: "u",
      openedAt: "2026-10-19T10:00:00Z",
      history: [],
      originThreadEntries: [],
    },
    head: "h1",
    items: [
      {
        kind: "ontology_module",
        itemId: "core",
        change: "modified",
        name: "Fictional core",
        oldReference: "core@a",
        newReference: "core@b",
        triples: null,
        changedFields: null,
      },
    ],
    checks: { checkRunId: "run", status: "pass", results: [], processResults: null },
    conflictCheck: {
      conflictCheckId: "conflicts",
      rulesVersion: "default@1",
      baseChecked: true,
      counts: { conflict: 1, check: 1, info: 0 },
      findings: [finding("example", "conflict"), finding("question", "check")],
      termLabels: {},
    },
    decisions: [],
    summary: { coverage: [], uncovered: [], callerCovered: [{ kind: "ontology_module", itemId: "core" }], callerCanMerge: true },
    openFindings: {
      checkRunMissing: false,
      failingCheckIds: [],
      notRunnableCheckIds: [],
      conflictCheckMissing: false,
      conflictFindingCount: 1,
      needsAcknowledgement: true,
    },
    ...overrides,
  };
}

describe("review page state", () => {
  it("lists open items most severe first and steps through them, skipping seen ones", () => {
    const loaded = reviewPageReducer(INITIAL_REVIEW_PAGE_STATE, { type: "headLoaded", head: "h1" });

    expect(openItemIds(review(), loaded)).toEqual(["example", "question", "core"]);
    expect(nextOpenItemId(review(), loaded, "example")).toBe("question");

    const seen = reviewPageReducer(loaded, { type: "itemSeen", itemId: "question", seen: true });
    expect(nextOpenItemId(review(), seen, "example")).toBe("core");
  });

  it("needs an acknowledgement to merge while conflicts are open, and forgets it on a new head", () => {
    const loaded = reviewPageReducer(INITIAL_REVIEW_PAGE_STATE, { type: "headLoaded", head: "h1" });
    expect(blockingCount(review())).toBe(1);
    expect(mergeReady(review(), loaded)).toBe(false);

    const acknowledged = reviewPageReducer(loaded, { type: "acknowledgementChanged", acknowledged: true });
    expect(mergeReady(review(), acknowledged)).toBe(true);

    const moved = reviewPageReducer(
      reviewPageReducer(acknowledged, { type: "itemSeen", itemId: "core", seen: true }),
      { type: "headLoaded", head: "h2" },
    );
    expect(moved.acknowledged).toBe(false);
    expect(moved.seenItemIds.size).toBe(0);
    expect(mergeReady(review({ head: "h2" }), moved)).toBe(false);
  });

  it("never offers a merge to a caller who cannot merge or on a closed change set", () => {
    const state = reviewPageReducer(
      reviewPageReducer(INITIAL_REVIEW_PAGE_STATE, { type: "headLoaded", head: "h1" }),
      { type: "acknowledgementChanged", acknowledged: true },
    );
    const notCovering = review({ summary: { coverage: [], uncovered: [], callerCovered: [], callerCanMerge: false } });

    expect(mergeReady(notCovering, state)).toBe(false);
    expect(mergeReady(review({ changeSet: { ...review().changeSet, state: "sent_back" } }), state)).toBe(false);
  });
});

describe("triples in plain language", () => {
  it("names terms by label or IRI end and common predicates by phrase", () => {
    const triple = plainTriple(`<${EX}Monk> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <${EX}Person> .`, {
      [`${EX}Monk`]: "Monk",
    });

    expect(triple).toEqual({
      subject: { kind: "term", iri: `${EX}Monk`, name: "Monk", label: "Monk" },
      predicateKey: "subClassOf",
      predicateName: "subClassOf",
      object: { kind: "term", iri: `${EX}Person`, name: "Person", label: null },
    });
    expect(plainTriple(`<${EX}Monk> <http://www.w3.org/2000/01/rdf-schema#label> "M\\"onk"@en .`, {})?.object).toEqual({
      kind: "text",
      text: 'M"onk',
      language: "en",
    });
    expect(plainTriple("not a triple", {})).toBeNull();
  });
});
