import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act } from "react";
import { createRoot, Root } from "react-dom/client";
import { ThemeProvider } from "../../theme/ThemeContext";
import { projection } from "../modelReview.testSupport";
import OntologyReviewSnippetViewer from "../review/OntologyReviewSnippetViewer";
import OntologyViewer from "./OntologyViewer";
import type { OntologyViewerModel } from "./types";

vi.mock("../../ui/editorConfig", () => ({ configureLocalMonaco: vi.fn() }));

// Exercise the real review/viewer/editor wrappers, substituting only Monaco's
// browser-specific implementation. Its event can arrive after readOnly changes.
vi.mock("@monaco-editor/react", () => ({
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

test("the original review snippet stays read-only and has no saved-result editing controls", async () => {
  const data = projection();
  data.snippet.content = "Original saved TBox";
  await act(async () => { root.render(
    <ThemeProvider><OntologyReviewSnippetViewer data={data} decisions={{}} t={translate} /></ThemeProvider>
  ); await vi.dynamicImportSettled(); });
  clickButton("ontologyViewer.raw");
  await act(async () => { await vi.dynamicImportSettled(); });
  expect(container.querySelector("textarea")!.readOnly).toBe(true);
  expect(container.querySelector("textarea")!.value).toBe("Original saved TBox");
  clickButton("Editor change");
  expect(container.querySelector("textarea")!.value).toBe("Original saved TBox");
  expect(Array.from(container.querySelectorAll("button")).some(button =>
    ["common.edit", "ontologyReview.merge.saveTbox"].includes(button.textContent ?? "")
    || button.getAttribute("aria-label") === "common.edit")).toBe(false);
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
