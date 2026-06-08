import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React from "react";
import { OntologyMergeReviewRow } from "../../../types/ontologyMergeReview";
import OntologyMergeEntityCard from "./OntologyMergeEntityCard";
import { buildInitialDecision } from "./ontologyMergeDecisionState";

const row: OntologyMergeReviewRow = {
  source: {
    iri: "http://example.org/sourceProperty",
    label: "Source property",
    entity_type: "object_property",
    labels: ["Source property"],
    alt_labels: [],
    definitions: [],
    superclasses: [],
    subproperties: ["http://example.org/parentProperty"],
    domains: [],
    ranges: [],
    merge_fields: [
      {
        predicate_iri: "http://www.w3.org/2000/01/rdf-schema#label",
        predicate_label: "label",
        action: "add",
        configured: false,
        source_value_count: 1,
      },
      {
        predicate_iri: "http://www.w3.org/2000/01/rdf-schema#subPropertyOf",
        predicate_label: "subPropertyOf",
        action: "add",
        configured: false,
        source_value_count: 1,
      },
    ],
    triples: [],
    turtle: ":sourceProperty a owl:ObjectProperty .",
  },
  suggestion: {
    operation: "review",
    target_iri: "http://example.org/targetProperty",
    confidence: {
      total: 0.8,
      lexical: 0.8,
      synonym: 0,
      structural: null,
      explanation: "close candidates",
    },
    rationale: "Human review required.",
  },
  candidates: [
    {
      entity: {
        iri: "http://example.org/targetProperty",
        label: "Target property",
        entity_type: "object_property",
        labels: ["Target property"],
        alt_labels: [],
        definitions: [],
        superclasses: [],
        subproperties: [],
        domains: [],
        ranges: [],
        merge_fields: [],
        triples: [],
        turtle: ":targetProperty a owl:ObjectProperty .",
      },
      confidence: {
        total: 0.8,
        lexical: 0.8,
        synonym: 0,
        structural: null,
        explanation: "candidate",
      },
    },
  ],
};

describe("OntologyMergeEntityCard", () => {
  it("requires a decision for review suggestions and exposes dynamic predicate choices", async () => {
    const onDecisionChange = jest.fn();
    const onSearchTargets = jest.fn().mockResolvedValue([]);
    const { rerender } = render(
      <OntologyMergeEntityCard
        row={row}
        decision={buildInitialDecision(row)}
        disabled={false}
        t={(key) => key}
        onDecisionChange={onDecisionChange}
        onSearchTargets={onSearchTargets}
      />
    );

    expect(
      (screen.getByLabelText("ontologyReview.merge.decision") as HTMLSelectElement).value
    ).toBe("");
    await userEvent.selectOptions(
      screen.getByLabelText("ontologyReview.merge.decision"),
      "merge"
    );
    expect(onDecisionChange).toHaveBeenCalledWith(
      expect.objectContaining({
        operation: "merge",
        target_iri: "http://example.org/targetProperty",
      })
    );

    rerender(
      <OntologyMergeEntityCard
        row={row}
        decision={{
          ...buildInitialDecision(row),
          operation: "merge",
          target_iri: "http://example.org/targetProperty",
        }}
        disabled={false}
        t={(key) => key}
        onDecisionChange={onDecisionChange}
        onSearchTargets={onSearchTargets}
      />
    );

    expect(screen.getByText("subPropertyOf")).toBeTruthy();
    expect(screen.getByText("http://www.w3.org/2000/01/rdf-schema#subPropertyOf")).toBeTruthy();
    expect(
      screen.getByText(":targetProperty a owl:ObjectProperty .")
    ).toBeTruthy();
  });
});
