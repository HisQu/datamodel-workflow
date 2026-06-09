import { render, screen } from "@testing-library/react";
import React from "react";
import { OntologyMergeConflict } from "../../../types/ontologyMergeReview";
import OntologyReviewPanel from "./OntologyReviewPanel";

jest.mock("../../ui/MarkdownRenderer", () => ({
  __esModule: true,
  default: ({ content }: { content: string }) => <div>{content}</div>,
}));

const conflict: OntologyMergeConflict = {
  conflict_id: "dangling_reference:test",
  kind: "dangling_reference",
  blocking: true,
  message: "A staged triple has an unresolved reference.",
  unresolved_iri: "http://example.org/Missing",
  affected_triples: [
    {
      subject: "http://example.org/Child",
      predicate: "http://www.w3.org/2000/01/rdf-schema#subClassOf",
      object: "http://example.org/Missing",
    },
  ],
  resolution_options: [
    "add http://example.org/Missing",
    "change or reject the affected operation",
  ],
};

describe("OntologyReviewPanel", () => {
  it("renders package conflict details for another decision attempt", () => {
    render(
      <OntologyReviewPanel
        t={(key) => key}
        data={null}
        reviewLoadError={null}
        loading={false}
        submitting={false}
        submitResult={null}
        conflicts={[conflict]}
        expandedSections={{
          prompts: false,
          explanation: false,
          tbox: false,
          abox: false,
        }}
        decisions={{}}
        allDecisionsComplete={false}
        unresolvedCount={0}
        onToggleSection={jest.fn()}
        onDecisionChange={jest.fn()}
        onCloseWithCleanup={jest.fn()}
        onOpenRejectConfirm={jest.fn()}
        onRetry={jest.fn()}
        onApplyMerge={jest.fn()}
      />
    );

    expect(screen.getByText("dangling_reference")).toBeTruthy();
    expect(screen.getByText("http://example.org/Missing")).toBeTruthy();
    expect(
      screen.getByText(
        "http://example.org/Child http://www.w3.org/2000/01/rdf-schema#subClassOf http://example.org/Missing"
      )
    ).toBeTruthy();
    expect(screen.getByText("change or reject the affected operation")).toBeTruthy();
  });
});
