import { describe, expect, it } from "vitest";
import { plainTriple } from "../diff/plainTriples";
import {
  INITIAL_REVIEW_PAGE_STATE,
  blockingCount,
  mergeReady,
  reviewPageReducer,
} from "./reviewPageState";
import { EX, fictionalBlockedReview, fictionalReview as review } from "./reviewFixtures";

describe("review page state", () => {
  // Spec: R-3: neither approval nor acknowledgement overrides a server block.
  it("refuses a blocked head even with permission, matching head and acknowledgement", () => {
    expect(mergeReady(fictionalBlockedReview(), { head: "h1", acknowledged: true, technical: false })).toBe(false);
  });
  it("needs an acknowledgement to merge while conflicts are open, and forgets it on a new head", () => {
    const loaded = reviewPageReducer(INITIAL_REVIEW_PAGE_STATE, { type: "headLoaded", head: "h1" });
    expect(blockingCount(review())).toBe(1);
    expect(mergeReady(review(), loaded)).toBe(false);

    const acknowledged = reviewPageReducer(loaded, { type: "acknowledgementChanged", acknowledged: true });
    expect(mergeReady(review(), acknowledged)).toBe(true);

    const moved = reviewPageReducer(reviewPageReducer(acknowledged, { type: "technicalToggled" }), { type: "headLoaded", head: "h2" });
    expect(moved.acknowledged).toBe(false);
    expect(moved.technical).toBe(true);
    expect(mergeReady(review({ head: "h2" }), moved)).toBe(false);
  });

  it("counts open possible duplicates as blocking", () => {
    expect(blockingCount(review({ openFindings: { ...review().openFindings, openCandidateCount: 2 } }))).toBe(3);
  });

  it("counts the questions a change brings that check nothing as blocking", () => {
    expect(blockingCount(review({ openFindings: { ...review().openFindings, uncheckedQuestionIds: ["q1@a", "q2@a"] } }))).toBe(3);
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
