import { OntologyMergeReviewRow } from "../../../types/ontologyMergeReview";
import {
  areAllDecisionsComplete,
  buildDecisionPayloads,
  buildInitialDecision,
  buildInitialDecisionMap,
  buildMergeFieldsForTarget,
} from "./ontologyMergeDecisionState";

function row(
  iri: string,
  operation: "add" | "merge" | "reject" | "review",
  options?: {
    targetIri?: string;
    predicates?: string[];
    sameFields?: string[];
    differentFields?: string[];
  }
): OntologyMergeReviewRow {
  const predicates = options?.predicates || [];
  return {
    source: {
      iri,
      label: iri.split("/").pop() || iri,
      entity_type: "class",
      labels: [],
      alt_labels: [],
      definitions: [],
      superclasses: [],
      subproperties: [],
      domains: [],
      ranges: [],
      merge_fields: predicates.map((predicateIri) => ({
        predicate_iri: predicateIri,
        predicate_label: predicateIri.split("#").pop() || predicateIri,
        action: "add",
        configured: false,
        source_value_count: 1,
      })),
      triples: [],
      turtle: "",
    },
    suggestion: {
      operation,
      target_iri: options?.targetIri || null,
      confidence: {
        total: 0.9,
        lexical: 0.9,
        synonym: 0,
        structural: null,
        explanation: "test",
      },
      rationale: "test",
    },
    candidates: options?.targetIri
      ? [
          {
            entity: {
              iri: options.targetIri,
              label: "Target",
              entity_type: "class",
              labels: [],
              alt_labels: [],
              definitions: [],
              superclasses: [],
              subproperties: [],
              domains: [],
              ranges: [],
              merge_fields: [],
              triples: [],
              turtle: "",
            },
            confidence: {
              total: 0.9,
              lexical: 0.9,
              synonym: 0,
              structural: null,
              explanation: "test",
            },
            same_fields: options.sameFields || [],
            different_fields: options.differentFields || predicates,
          },
        ]
      : [],
  };
}

describe("ontology merge decision state", () => {
  it("initializes add, merge and reject suggestions but leaves review unresolved", () => {
    expect(buildInitialDecision(row("http://example.org/Add", "add")).operation).toBe("add");
    expect(buildInitialDecision(row("http://example.org/Reject", "reject")).operation).toBe(
      "reject"
    );
    expect(
      buildInitialDecision(
        row("http://example.org/Merge", "merge", {
          targetIri: "http://example.org/Target",
        })
      )
    ).toMatchObject({
      operation: "merge",
      target_iri: "http://example.org/Target",
    });
    expect(buildInitialDecision(row("http://example.org/Review", "review")).operation).toBe("");
  });

  it("defaults all available dynamic merge fields to add", () => {
    const decision = buildInitialDecision(
      row("http://example.org/Merge", "merge", {
        targetIri: "http://example.org/Target",
        predicates: [
          "http://www.w3.org/2000/01/rdf-schema#label",
          "http://www.w3.org/2000/01/rdf-schema#subPropertyOf",
        ],
      })
    );
    expect(decision.fields).toEqual({
      "http://www.w3.org/2000/01/rdf-schema#label": "add",
      "http://www.w3.org/2000/01/rdf-schema#subPropertyOf": "add",
    });
  });

  it("marks identical target fields as automatic rejects", () => {
    const label = "http://www.w3.org/2000/01/rdf-schema#label";
    const definition = "http://www.w3.org/2004/02/skos/core#definition";
    const reviewRow = row("http://example.org/Merge", "merge", {
      targetIri: "http://example.org/Target",
      predicates: [label, definition],
      sameFields: [label],
      differentFields: [definition],
    });

    expect(
      buildMergeFieldsForTarget(reviewRow, "http://example.org/Target")
    ).toEqual({
      [label]: "reject",
      [definition]: "add",
    });
  });

  it("gates completion until review suggestions receive a primary decision", () => {
    const rows = [
      row("http://example.org/Add", "add"),
      row("http://example.org/Review", "review"),
    ];
    const decisions = buildInitialDecisionMap(rows);
    expect(areAllDecisionsComplete(rows, decisions)).toBe(false);
    decisions["http://example.org/Review"] = {
      ...decisions["http://example.org/Review"],
      operation: "reject",
    };
    expect(areAllDecisionsComplete(rows, decisions)).toBe(true);
  });

  it("emits only explicit non-add predicate overrides", () => {
    const rows = [
      row("http://example.org/Property", "merge", {
        targetIri: "http://example.org/TargetProperty",
        predicates: [
          "http://www.w3.org/2000/01/rdf-schema#label",
          "http://www.w3.org/2000/01/rdf-schema#subPropertyOf",
          "http://www.w3.org/2004/02/skos/core#definition",
        ],
      }),
    ];
    const decisions = buildInitialDecisionMap(rows);
    decisions["http://example.org/Property"].fields[
      "http://www.w3.org/2000/01/rdf-schema#subPropertyOf"
    ] = "reject";
    decisions["http://example.org/Property"].fields[
      "http://www.w3.org/2004/02/skos/core#definition"
    ] = "replace";
    const payload = buildDecisionPayloads(rows, decisions);
    expect(payload[0]).toEqual({
      operation: "merge",
      source_iri: "http://example.org/Property",
      target_iri: "http://example.org/TargetProperty",
      fields: {
        "http://www.w3.org/2000/01/rdf-schema#subPropertyOf": "reject",
        "http://www.w3.org/2004/02/skos/core#definition": "replace",
      },
    });
  });

  it("includes automatic rejects for identical fields in the payload", () => {
    const label = "http://www.w3.org/2000/01/rdf-schema#label";
    const definition = "http://www.w3.org/2004/02/skos/core#definition";
    const rows = [
      row("http://example.org/Source", "merge", {
        targetIri: "http://example.org/Target",
        predicates: [label, definition],
        sameFields: [label],
        differentFields: [definition],
      }),
    ];

    expect(buildDecisionPayloads(rows, buildInitialDecisionMap(rows))[0]).toEqual({
      operation: "merge",
      source_iri: "http://example.org/Source",
      target_iri: "http://example.org/Target",
      fields: {
        [label]: "reject",
      },
    });
  });
});
