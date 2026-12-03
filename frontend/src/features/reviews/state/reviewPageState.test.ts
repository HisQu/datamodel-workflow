import { describe, expect, it } from "vitest";
import type { ConflictLevel, DependentFinding } from "../../../api/content/reviewDecoders";
import { plainTriple } from "../diff/plainTriples";
import {
  INITIAL_REVIEW_PAGE_STATE,
  blockingCount,
  mergeReady,
  nextStep,
  openMergeDecisions,
  reviewPageReducer,
} from "./reviewPageState";
import { EX, fictionalBlockedReview, fictionalReview as review, servedActions } from "./reviewFixtures";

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

  it("counts an accepted result in conflict with the change as needing attention (#247)", () => {
    const checked = review();
    if (checked.conflictCheck === null) throw new Error("the fixture has a conflict check");
    const result = (level: ConflictLevel): DependentFinding => ({ level, module: "data", kind: "result", identifier: "thread#7", document: "doc@1", term: `${EX}livesIn`, termChangeKinds: ["removed"], renamedTo: null });
    const dependents = [result("conflict"), result("check")];
    expect(blockingCount({ ...checked, conflictCheck: { ...checked.conflictCheck, dependents } })).toBe(blockingCount(checked) + 1);
  });

  it("counts the questions a change brings that check nothing as blocking", () => {
    expect(blockingCount(review({ openFindings: { ...review().openFindings, uncheckedQuestionIds: ["q1@a", "q2@a"] } }))).toBe(3);
  });

  it("never offers a merge the server refuses the caller", () => {
    const state = reviewPageReducer(
      reviewPageReducer(INITIAL_REVIEW_PAGE_STATE, { type: "headLoaded", head: "h1" }),
      { type: "acknowledgementChanged", acknowledged: true },
    );

    expect(mergeReady(review({ actions: servedActions({ merge: "curates_none" }) }), state)).toBe(false);
    expect(mergeReady(review({ actions: servedActions({ merge: "change_set_state" }) }), state)).toBe(false);
  });
});

/**
 * Spec: 3 Dec 11:10 (IM-DATA-MODEL), "do i need to go through 62 manually": the count is the decisions merge admission
 * requires, read from the facts module B serves for it (`content/reviews/rules.py`): `merge_blocks` (one send-back),
 * `open_findings` (`OpenFindings.any`, the one acknowledgement `merge_acknowledgements` asks for, open possible
 * duplicates included) and `uncovered_items` (each item still waiting for another curator). Nothing else counts.
 */
describe("open merge decisions", () => {
  const none = { checkRunMissing: false, failingCheckIds: [], notRunnableCheckIds: [], conflictCheckMissing: false, conflictFindingCount: 0, openCandidateCount: 0, uncheckedQuestionIds: [], needsAcknowledgement: false };
  const clear = () => review({ openFindings: none, conflictCheck: null });

  it("counts nothing when admission needs nothing, however many units are unmarked", () => {
    expect(openMergeDecisions(clear()).total).toBe(0);
  });

  it("counts every open finding, open possible duplicates included, as the one confirmation", () => {
    const open = review({ openFindings: { ...none, conflictFindingCount: 7, openCandidateCount: 3, failingCheckIds: ["c"], needsAcknowledgement: true } });
    expect(openMergeDecisions(open)).toEqual({ blocked: false, confirmation: true, approvals: 0, total: 1 });
  });

  it("counts a block once, however many violations it lists", () => {
    const blocked = fictionalBlockedReview();
    expect(openMergeDecisions({ ...blocked, openFindings: none }).total).toBe(1);
  });

  // Sol r1 P2: the viewer's own routine work merges without another approval, so only B's refusal makes approvals open.
  it("counts no approval while module B admits the merge, though items are uncovered", () => {
    const own = clear();
    const summary = { ...own.summary, uncovered: [{ kind: "workflow" as const, itemId: "routine" }] };
    expect(openMergeDecisions({ ...own, summary }).total).toBe(0);
  });

  it("counts each item waiting for another curator while B refuses the merge for them, not one the viewer covers", () => {
    const waiting = { ...clear(), actions: servedActions({ merge: "approvals_missing" }) };
    const summary = {
      ...waiting.summary,
      uncovered: [{ kind: "ontology_module" as const, itemId: "core" }, { kind: "ontology_module" as const, itemId: "events" }],
      callerCovered: [{ kind: "ontology_module" as const, itemId: "core" }],
    };
    expect(openMergeDecisions({ ...waiting, summary })).toEqual({ blocked: false, confirmation: false, approvals: 1, total: 1 });
  });

  // Spec: 3 Dec 11:08, "first: What to do here now": one sentence, from the first decision admission leaves.
  it("says to fix a block first, then who must approve, then to confirm, else to merge", () => {
    expect(nextStep({ blocked: true, confirmation: true, approvals: 1, total: 3 })).toBe("blocked");
    // Approvals first: the merge that takes the confirmation is refused until they are given (Sol r1 P2).
    expect(nextStep({ blocked: false, confirmation: true, approvals: 1, total: 2 })).toBe("approvals");
    expect(nextStep({ blocked: false, confirmation: true, approvals: 0, total: 1 })).toBe("confirm");
    expect(nextStep(openMergeDecisions(clear()))).toBe("merge");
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
