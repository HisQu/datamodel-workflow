import { describe, expect, it } from "vitest";
import type { CandidateListing, CandidateView, FieldComparison } from "../../../api/content/curationApi";
import {
  candidatesForTerm,
  decidedByPerson,
  distinctNames,
  initialDraft,
  percent,
  resolutionRequest,
  withTarget,
} from "./candidateModel";

const EX = "http://example.invalid/fictional#";
const LABEL = "http://www.w3.org/2000/01/rdf-schema#label";
const ALT = "http://www.w3.org/2004/02/skos/core#altLabel";

function field(predicate: string, differs: boolean, defaultAction: FieldComparison["defaultAction"]): FieldComparison {
  return { predicate, termValues: [], targetValues: [], differs, defaultAction };
}

function view(
  id: string,
  target: string,
  total: number,
  state: "open" | "resolved",
  fields: readonly FieldComparison[],
  suggestsMerge = false,
): CandidateView {
  return {
    candidate: {
      candidateId: id,
      term: `${EX}Abbey`,
      target: `${EX}${target}`,
      scores: { total, lexical: total, semantic: null, structural: 1 },
      evidence: [],
      sources: [],
      state,
      foundAtHead: "h1",
      resolution: null,
      history: [],
    },
    termSummary: null,
    targetSummary: null,
    fields,
    needsResolution: total >= 0.75,
    suggestsMerge,
  };
}

const MONASTERY = view("c1", "Monastery", 0.97, "open", [field(LABEL, true, "skip"), field(ALT, false, "add")], true);
const PRIORY = view("c2", "Priory", 0.8, "open", [field(ALT, true, "add")]);
const OLD = view("c3", "Convent", 0.99, "resolved", []);

describe("candidateModel", () => {
  it("lists a term's proposals open first, best first", () => {
    const listing: CandidateListing = {
      head: "h",
      candidates: [PRIORY, OLD, MONASTERY],
      modules: [],
      bulkKeepThreshold: 0.5,
    };
    expect(candidatesForTerm(listing, `${EX}Abbey`).map((entry) => entry.candidate.candidateId)).toEqual([
      "c1",
      "c2",
      "c3",
    ]);
    expect(candidatesForTerm(null, `${EX}Abbey`)).toEqual([]);
  });

  it("starts with merge where the server suggests it, identical fields skipped", () => {
    const draft = initialDraft(MONASTERY);
    expect(draft.kind).toBe("merge_into");
    expect(draft.fieldChoices).toEqual({ [LABEL]: "skip", [ALT]: "skip" });
    expect(initialDraft(PRIORY).kind).toBe("keep_new");
  });

  it("recomputes the field defaults for another target, as v1", () => {
    const moved = withTarget({ ...initialDraft(MONASTERY), fieldChoices: { [LABEL]: "replace" } }, PRIORY);
    expect(moved.candidateId).toBe("c2");
    expect(moved.fieldChoices).toEqual({ [ALT]: "add" });
  });

  it("sends only what the chosen resolution uses", () => {
    const merge = resolutionRequest(
      { ...initialDraft(MONASTERY), narrower: true, module: "m", reason: " same " },
      "h1",
    );
    expect(merge).toEqual({
      expectedHead: "h1",
      kind: "merge_into",
      fieldChoices: [
        { predicate: LABEL, action: "skip" },
        { predicate: ALT, action: "skip" },
      ],
      narrower: false,
      module: null,
      reason: "same",
    });
    const keep = resolutionRequest({ ...initialDraft(PRIORY), narrower: true, module: "m" }, "h1");
    expect(keep).toMatchObject({ kind: "keep_new", fieldChoices: [], narrower: true, module: "m" });
    expect(percent(0.876)).toBe("88%");
    expect(percent(null)).toBeNull();
  });

  // Spec: #242, Sol review r1 (1 Dec): the reopened history lists only what a person decided. The matcher dismisses or
  // supersedes a proposal by itself, with no one named, when its target or term is gone at a head.
  it("counts a resolution or a person's dismissal as decided, never the matcher's own", () => {
    const closed = (state: "dismissed" | "superseded", actor: string | null): CandidateView => ({
      ...PRIORY,
      candidate: { ...PRIORY.candidate, state, history: [{ state, actor, at: "2026-12-01T10:00:00Z", reason: "" }] },
    });
    expect(decidedByPerson(closed("dismissed", "u-ada"))).toBe(true);
    expect(decidedByPerson(closed("dismissed", null))).toBe(false);
    expect(decidedByPerson(closed("superseded", null))).toBe(false);
    expect(decidedByPerson(PRIORY)).toBe(false);
    expect(
      decidedByPerson({
        ...OLD,
        candidate: {
          ...OLD.candidate,
          resolution: { actor: "u-ada" } as unknown as NonNullable<CandidateView["candidate"]["resolution"]>,
        },
      }),
    ).toBe(true);
  });

  // Spec: the orchestrator's image check, 1 Dec (#242 walk): "Monastery: Kept apart from Monastery" says not which is
  // which. Where term and target share a name, each is also named as the ontology viewer names it, unless that adds nothing.
  it("tells a term and its target apart where they share a name, and only there", () => {
    expect(
      distinctNames({ iri: `${EX}FoundedMonastery`, name: "Monastery" }, { iri: `${EX}Monastery`, name: "Monastery" }),
    ).toEqual({ term: "Monastery (FoundedMonastery)", target: "Monastery" });
    expect(distinctNames({ iri: `${EX}Abbas`, name: "Abt" }, { iri: `${EX}Abbot`, name: "Abbot" })).toEqual({
      term: "Abt",
      target: "Abbot",
    });
  });
});
