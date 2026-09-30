import React from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { OntologyMergeReviewData } from "../../../types/ontologyMergeReview";
import OntologyReviewSnippetViewer from "./OntologyReviewSnippetViewer";

jest.mock("../../../theme/ThemeContext", () => ({
  useTheme: () => ({ theme: "light" }),
}));

jest.mock("@monaco-editor/react", () => ({
  __esModule: true,
  default: ({
    value,
    options,
    onChange,
  }: {
    value: string;
    options: { readOnly: boolean };
    onChange: (value: string) => void;
  }) => (
    <textarea
      aria-label="Turtle editor"
      value={value}
      readOnly={options.readOnly}
      onChange={(event) => onChange(event.target.value)}
    />
  ),
}));

test.each([true, false])(
  "TBox editing is paused during save (viewer DTO present: %s)",
  (hasViewerModel) => {
    const data: OntologyMergeReviewData = {
      regest_id: "10300057",
      version: "1.0.0",
      target_ontology_version: "1.0.0",
      explanation: "",
      prompts: { system: "", user: "" },
      tbox: "original draft",
      abox: "",
      rows: [],
      target_documents: [],
      review_entity_count: 0,
      broad_snippet_entity_count: 0,
      snippet_viewer_model: hasViewerModel
        ? {
            source: {
              branch: "dev",
              version: "review:10300057:1.0.0",
              ttlSha256: "hash",
              classification: "explicit_normalized",
              warnings: [],
            },
            entitiesByType: {
              classes: [],
              objectProperties: [],
              dataProperties: [],
              annotationProperties: [],
            },
          }
        : undefined,
    };
    const onTboxDraftChange = jest.fn();
    const props = {
      data,
      decisions: {},
      editingTbox: false,
      savingTbox: false,
      tboxDraft: data.tbox,
      tboxEditError: null,
      disabled: false,
      t: (key: string) => key,
      onStartTboxEdit: jest.fn(),
      onTboxDraftChange,
      onCancelTboxEdit: jest.fn(),
      onSaveTbox: jest.fn(),
    };
    const { rerender } = render(<OntologyReviewSnippetViewer {...props} />);
    userEvent.click(screen.getByRole("button", { name: "common.edit" }));
    expect(props.onStartTboxEdit).toHaveBeenCalledTimes(1);
    rerender(<OntologyReviewSnippetViewer {...props} editingTbox={true} />);

    const editor = screen.getByRole("textbox", {
      name: "Turtle editor",
    }) as HTMLTextAreaElement;
    expect(editor.readOnly).toBe(false);
    userEvent.type(editor, "x");
    expect(onTboxDraftChange).toHaveBeenCalledWith(`${data.tbox}x`);
    onTboxDraftChange.mockClear();

    rerender(
      <OntologyReviewSnippetViewer
        {...props}
        editingTbox={true}
        savingTbox={true}
        disabled={true}
      />
    );
    expect(editor.readOnly).toBe(true);
    userEvent.type(editor, "late edit");
    expect(onTboxDraftChange).not.toHaveBeenCalled();

    rerender(<OntologyReviewSnippetViewer {...props} editingTbox={true} />);
    expect(editor.readOnly).toBe(false);
    userEvent.type(editor, "y");
    expect(onTboxDraftChange).toHaveBeenCalledWith(`${data.tbox}y`);
  }
);
