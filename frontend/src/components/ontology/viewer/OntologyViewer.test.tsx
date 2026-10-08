/* eslint-disable testing-library/no-unnecessary-act -- ReactDOM roots require act; this test does not use Testing Library. */
import React, { act } from "react";
import { createRoot, Root } from "react-dom/client";
import { ThemeProvider } from "../../../theme/ThemeContext";
import type { OntologyMergeReviewData } from "../../../types/ontologyMergeReview";
import OntologyReviewSnippetViewer from "../review/OntologyReviewSnippetViewer";
import OntologyViewer from "./OntologyViewer";
import type { OntologyViewerModel } from "./types";

// Exercise the real review/viewer/editor wrappers, substituting only Monaco's
// browser-specific implementation. Its event can arrive after readOnly changes.
jest.mock("@monaco-editor/react", () => ({
  __esModule: true,
  default: ({ value, options, onChange }: {
    value: string;
    options: { readOnly: boolean };
    onChange: (value: string) => void;
  }) => (
    <div>
      <textarea aria-label="Turtle editor" value={value} readOnly={options.readOnly} onChange={() => {}} />
      <button type="button" onClick={() => onChange("Changed draft")}>Editor change</button>
    </div>
  ),
}));

const model: OntologyViewerModel = {
  source: { branch: "main", version: "v1.0.0", ttlSha256: "fixture", classification: "explicit_normalized", warnings: [] },
  entitiesByType: { classes: [], objectProperties: [], dataProperties: [], annotationProperties: [] },
};
const translate = (key: string) => key;
let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  HTMLElement.prototype.scrollIntoView = jest.fn();
  window.localStorage.clear();
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

function clickButton(label: string) {
  const button = Array.from(container.querySelectorAll("button"))
    .find((candidate) => candidate.textContent === label || candidate.getAttribute("aria-label") === label);
  expect(button).toBeDefined();
  act(() => button!.click());
}

test.each([true, false])("TBox draft freezes during save and can resume after a failed save (structured model: %s)", (withModel) => {
  const change = jest.fn();
  const save = jest.fn();
  const data: OntologyMergeReviewData = {
    regest_id: "10300001", version: "1.0.0", target_ontology_version: "1.0.0",
    explanation: "", prompts: { system: "", user: "" }, tbox: "Stored TBox", abox: "",
    rows: [], target_documents: [], review_entity_count: 0, broad_snippet_entity_count: 0,
    snippet_viewer_model: withModel ? model : undefined,
  };
  const render = (editing: boolean, saving: boolean) => act(() => root.render(
    <ThemeProvider>
      <OntologyReviewSnippetViewer
        data={data} decisions={{}} editingTbox={editing} savingTbox={saving}
        tboxDraft="Draft being saved" tboxEditError={null} disabled={false} t={translate}
        onStartTboxEdit={() => {}} onTboxDraftChange={change} onCancelTboxEdit={() => {}}
        onSaveTbox={save}
      />
    </ThemeProvider>
  ));

  render(false, false);
  clickButton("common.edit");
  render(true, false);
  expect(container.querySelector("textarea")!.readOnly).toBe(false);
  clickButton("Editor change");
  expect(change).toHaveBeenCalledWith("Changed draft");
  clickButton("ontologyReview.merge.saveTbox");
  expect(save).toHaveBeenCalledTimes(1);

  render(true, true);
  const editor = container.querySelector("textarea")!;
  expect(editor.readOnly).toBe(true);
  expect(editor.value).toBe("Draft being saved");
  const saveControls = Array.from(container.querySelectorAll("button"))
    .filter((button) => ["common.cancel", "ontologyReview.merge.savingTbox"].includes(button.textContent || ""));
  expect(saveControls).toHaveLength(2);
  expect(saveControls.every((button) => button.disabled)).toBe(true);
  clickButton("Editor change");
  expect(change).toHaveBeenCalledTimes(1);

  render(true, false);
  expect(container.querySelector("textarea")!.readOnly).toBe(false);
  clickButton("Editor change");
  expect(change).toHaveBeenCalledTimes(2);
});

test("relations keep the unresolved-review warning visible when the entity is selected", () => {
  const iri = "https://example.org/Person";
  const relationModel: OntologyViewerModel = {
    ...model,
    entitiesByType: {
      ...model.entitiesByType,
      classes: [{ iri, type: "classes", label: [{ value: "Person" }], definition: [], parents: [], children: [], domain: [], range: [] }],
    },
  };
  act(() => root.render(
    <OntologyViewer
      model={relationModel} displayMode="structured" entityType="relations" selectedEntityIri={iri}
      highlightedEntityIris={[iri]} highlightedEntityTitle="Review decision pending"
      storageScope="test-relations" onDisplayModeChange={() => {}} onEntityTypeChange={() => {}}
      onSelectEntity={() => {}} t={translate}
    />
  ));

  const entityButton = container.querySelector(`button[title="${iri}"]`)!;
  expect(entityButton).not.toBeNull();
  expect(entityButton.querySelector('[aria-label="Review decision pending"]')).not.toBeNull();
});

test("source warnings start collapsed and expand within the shared viewer", () => {
  act(() => root.render(
    <OntologyViewer
      model={{ ...model, source: { ...model.source, warnings: ["Imported graph omitted."] } }}
      displayMode="structured" entityType="classes" selectedEntityIri={null}
      storageScope="test-warnings" onDisplayModeChange={() => {}} onEntityTypeChange={() => {}}
      onSelectEntity={() => {}} t={translate}
    />
  ));

  const details = container.querySelector("details")!;
  expect(details).not.toBeNull();
  expect(details.open).toBe(false);
  expect(details.querySelector("summary")?.textContent).toContain("ontologyViewer.warnings (1)");
  expect(details.textContent).toContain("Imported graph omitted.");
  act(() => details.querySelector("summary")!.click());
  expect(details.open).toBe(true);
});

test.each(["classes", "relations"] as const)("an unmatched annotation never selects an unrelated default in %s", (pane) => {
  const entity = { iri: "https://example.org/Person", type: "classes" as const,
    label: [{ value: "Person" }], definition: [], parents: [], children: [], domain: [], range: [] };
  const props = {
    model: { ...model, entitiesByType: { ...model.entitiesByType, classes: [entity] } },
    displayMode: "structured" as const, entityType: pane, selectedEntityIri: null,
    storageScope: "test-no-match", onDisplayModeChange: () => {}, onEntityTypeChange: () => {},
    onSelectEntity: () => {}, t: translate,
  };
  act(() => root.render(<OntologyViewer {...props} selectDefaultEntity={false} />));
  expect(container.querySelector("h3")).toBeNull();
  act(() => root.render(<OntologyViewer {...props} selectDefaultEntity={false} selectedEntityIri={entity.iri} />));
  expect(container.querySelector("h3")?.textContent).toBe("Person");
});
