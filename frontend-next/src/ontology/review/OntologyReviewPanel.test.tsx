import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import OntologyReviewPanel, { type OntologyReviewPanelProps } from "./OntologyReviewPanel";
import { buildInitialDecisionMap } from "./ontologyMergeDecisionState";
import { reviewData } from "./reviewFixtures";

function props(): OntologyReviewPanelProps {
  const data = reviewData();
  return {
    t: (key) => key, data, loading: false, submitting: false, reviewLoadError: null,
    editingTbox: false, savingTbox: false, tboxDraft: "", tboxEditError: null,
    editingAbox: false, savingAbox: false, aboxDraft: "", aboxEditError: null,
    submitResult: null, conflicts: [], expandedSections: { prompts: false, explanation: false, tbox: false, abox: false },
    decisions: buildInitialDecisionMap(data.rows, data.target_documents), targetDocuments: data.target_documents,
    allDecisionsComplete: false, unresolvedCount: 1, onToggleSection: vi.fn(), onDecisionChange: vi.fn(),
    onStartTboxEdit: vi.fn(), onTboxDraftChange: vi.fn(), onCancelTboxEdit: vi.fn(), onSaveTbox: vi.fn(),
    onStartAboxEdit: vi.fn(), onAboxDraftChange: vi.fn(), onCancelAboxEdit: vi.fn(), onSaveAbox: vi.fn(),
    onClose: vi.fn(), onOpenRejectConfirm: vi.fn(), onRetry: vi.fn(), onPrepareMerge: vi.fn(),
  };
}

test("review choices remain local callbacks and an unresolved row cannot apply", () => {
  const value = props();
  const { rerender } = render(<OntologyReviewPanel {...value} />);
  expect(screen.getByRole("button", { name: "ontologyReview.merge.apply" })).toBeDisabled();
  fireEvent.change(screen.getByRole("combobox", { name: "ontologyReview.merge.decision" }), { target: { value: "reject" } });
  expect(value.onDecisionChange).toHaveBeenCalledWith(value.data!.rows[0].source.iri,
    expect.objectContaining({ operation: "reject" }));
  rerender(<OntologyReviewPanel {...value} allDecisionsComplete />);
  fireEvent.click(screen.getByRole("button", { name: "ontologyReview.merge.apply" }));
  expect(value.onPrepareMerge).toHaveBeenCalledOnce();
  fireEvent.click(screen.getByRole("button", { name: "common.cancel" }));
  expect(value.onClose).toHaveBeenCalledOnce();
});

test("a pending snippet save freezes review and closing controls", () => {
  render(<OntologyReviewPanel {...props()} allDecisionsComplete savingTbox />);
  expect(screen.getByRole("button", { name: "ontologyReview.merge.apply" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "ontologyReview.retry.action" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "ontologyReview.reject.action" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "common.cancel" })).toBeDisabled();
  expect(screen.getByRole("combobox", { name: "ontologyReview.merge.decision" })).toBeDisabled();
});
