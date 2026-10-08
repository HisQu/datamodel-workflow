import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import OntologyReviewPanel from "./OntologyReviewPanel";

jest.mock("../../ui/MarkdownRenderer", () => ({ __esModule: true, default: () => null }));
jest.mock("../TtlMonacoEditor", () => ({ __esModule: true, default: () => null }));
jest.mock("./OntologyReviewSnippetViewer", () => ({ __esModule: true,
  default: ({ tboxDraft, savingTbox }: { tboxDraft: string; savingTbox: boolean }) =>
    <textarea aria-label="TBox draft" value={tboxDraft} readOnly={savingTbox} onChange={() => {}} />,
}));

test("merge review resizes with pointer and keyboard while retaining the draft and save guards", () => {
  const props: React.ComponentProps<typeof OntologyReviewPanel> = {
    t: (key, options) => String(options?.defaultValue ?? key),
    data: { regest_id: "demo-record", version: "1.0.0", target_ontology_version: "2.0.0",
      explanation: "", prompts: { system: "", user: "" }, tbox: "fixture", abox: "",
      rows: [], target_documents: [], review_entity_count: 0, broad_snippet_entity_count: 0 },
    reviewLoadError: null, loading: false, submitting: false,
    editingTbox: true, savingTbox: true, tboxDraft: "Draft being saved", tboxEditError: null,
    editingAbox: false, savingAbox: false, aboxDraft: "", aboxEditError: null,
    submitResult: null, conflicts: [], expandedSections: { prompts: false, explanation: false, tbox: true, abox: false },
    decisions: {}, targetDocuments: [], allDecisionsComplete: true, unresolvedCount: 0,
    onToggleSection: jest.fn(), onDecisionChange: jest.fn(), onStartTboxEdit: jest.fn(),
    onTboxDraftChange: jest.fn(), onCancelTboxEdit: jest.fn(), onSaveTbox: jest.fn(),
    onStartAboxEdit: jest.fn(), onAboxDraftChange: jest.fn(), onCancelAboxEdit: jest.fn(),
    onSaveAbox: jest.fn(), onCloseWithCleanup: jest.fn(), onOpenRejectConfirm: jest.fn(),
    onRetry: jest.fn(), onPrepareMerge: jest.fn(),
  };
  const view = render(<OntologyReviewPanel {...props} />);
  const separator = screen.getByRole("separator", { name: "Resize ontology and review panels" });
  const draft = screen.getByRole("textbox", { name: "TBox draft" }) as HTMLTextAreaElement;
  expect(separator.getAttribute("aria-valuenow")).toBe("50");
  fireEvent.keyDown(separator, { key: "ArrowRight" });
  expect(separator.getAttribute("aria-valuenow")).toBe("54");
  fireEvent.keyDown(separator, { key: "End" });
  expect(separator.getAttribute("aria-valuenow")).toBe("75");
  fireEvent.keyDown(separator, { key: "Home" });
  expect(separator.getAttribute("aria-valuenow")).toBe("25");
  // eslint-disable-next-line testing-library/no-node-access -- Pointer resizing measures the split container's geometry.
  jest.spyOn(separator.parentElement!, "getBoundingClientRect").mockReturnValue({ left: 0, width: 1000 } as DOMRect);
  fireEvent.pointerDown(separator);
  const move = new Event("pointermove", { bubbles: true });
  Object.defineProperty(move, "clientX", { value: 600 });
  fireEvent(window, move);
  fireEvent.pointerUp(window);
  expect(separator.getAttribute("aria-valuenow")).toBe("60");
  expect(screen.getByRole("textbox", { name: "TBox draft" })).toBe(draft);
  expect(draft.value).toBe("Draft being saved");
  expect(draft.readOnly).toBe(true);
  expect((screen.getByRole("button", { name: "ontologyReview.merge.apply" }) as HTMLButtonElement).disabled).toBe(true);
  view.rerender(<OntologyReviewPanel {...props} editingTbox={false} savingTbox={false} />);
  fireEvent.click(screen.getByRole("button", { name: "ontologyReview.merge.apply" }));
  expect(props.onPrepareMerge).toHaveBeenCalledTimes(1);
});
