import { describe, expect, it } from "vitest";
import { plainTriple } from "../diff/plainTriples";
import {
  INITIAL_REVIEW_PAGE_STATE,
  blockingCount,
  mergeReady,
  nextOpenItemId,
  openItemIds,
  reviewPageReducer,
} from "./reviewPageState";
import { EX, fictionalReview as review } from "./reviewFixtures";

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
