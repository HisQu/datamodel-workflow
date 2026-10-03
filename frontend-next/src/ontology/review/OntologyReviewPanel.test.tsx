import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import OntologyReviewPanel, { type OntologyReviewPanelProps } from "./OntologyReviewPanel";
import { buildInitialDecisionMap } from "./ontologyMergeDecisionState";
import { projection } from "../modelReview.testSupport";

function props(): OntologyReviewPanelProps {
  const data = projection();
  return {
    t: key => key, data, submitting: false, conflicts: [],
    decisions: buildInitialDecisionMap(data.rows, data.target_documents),
    onDecisionChange: vi.fn(), onPrepareMerge: vi.fn(),
  };
}

test("unresolved rows cannot preview and choices remain local callbacks", () => {
  const value = props();
  const { rerender } = render(<OntologyReviewPanel {...value} />);
  expect(screen.getByRole("button", { name: "modelMerge.preview" })).toBeDisabled();
  fireEvent.change(screen.getByRole("combobox", { name: "ontologyReview.merge.decision" }), { target: { value: "reject" } });
  expect(value.onDecisionChange).toHaveBeenCalledWith(value.data.rows[0].source.iri,
    expect.objectContaining({ operation: "reject" }));
  rerender(<OntologyReviewPanel {...value} decisions={{
    [value.data.rows[0].source.iri]: { operation: "reject", target_iri: "", fields: {} },
  }} />);
  fireEvent.click(screen.getByRole("button", { name: "modelMerge.preview" }));
  expect(value.onPrepareMerge).toHaveBeenCalledOnce();
  expect(screen.queryByRole("button", { name: "ontologyReview.merge.apply" })).not.toBeInTheDocument();
});

test("jump to unresolved moves keyboard focus and a locked edit cannot change decisions", () => {
  HTMLElement.prototype.scrollIntoView = vi.fn();
  const value = props();
  const { rerender } = render(<OntologyReviewPanel {...value} />);
  fireEvent.click(screen.getByRole("button", { name: "ontologyReview.merge.jumpToNextUnresolved" }));
  expect(document.activeElement).toHaveAttribute("aria-label", "Source person");
  rerender(<OntologyReviewPanel {...value} disabled />);
  expect(screen.getByRole("combobox", { name: "ontologyReview.merge.decision" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "modelMerge.preview" })).toBeDisabled();
});
