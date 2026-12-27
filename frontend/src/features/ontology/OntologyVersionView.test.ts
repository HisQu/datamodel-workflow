// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listOntologyTerms, type OntologyModule } from "../../api/content/ontologyApi";
import OntologyVersionView from "./OntologyVersionView";
import { readOntologyView } from "./ontologySelection";

/**
 * Spec: REV-07 (review of 10 Nov); IM-DATA-MODEL, F77 "a real empty state when a project has no data model";
 * IM-THREAD O5, a person who meets a dead end has a way on. A version without an ontology module of its own
 * offers the project's New Run, where the Workflow that builds or imports one is chosen (the orchestrator,
 * 10 Nov). Fictional data only.
 */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }) }));
vi.mock("../../api/content/ontologyApi", () => ({ listOntologyTerms: vi.fn(), searchOntologyTerms: vi.fn() }));
vi.mock("./browse/ReferenceVocabularies", () => ({
  default: ({ commit }: { commit: string }) => createElement("p", { "data-vocabularies": commit }),
}));
vi.mock("../threads", () => ({
  NewThreadButton: ({ projectId }: { projectId: string }) =>
    createElement("button", { type: "button", "data-project": projectId }, "new run"),
  useShippedWorkflow: () => ({ state: { status: "loading" }, reload: vi.fn(), refresh: vi.fn() }),
  useThreadPreparation: () => ({ prepare: vi.fn() }),
  useHerePath: () => "/data-model",
}));
vi.mock("../../projects/projectContext", () => ({ useProjects: () => ({}), servedProjectDecision: () => null }));

const PROJECT = "fictional-project";
let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

/** The DMW basis a new project inherits: a library's module, none of the project's own. */
const INHERITED: OntologyModule = {
  reference: `fictional-basis@${"b".repeat(40)}`,
  itemId: "fictional-basis",
  name: "DMW basis",
  graph: "model",
  core: true,
  library: { projectId: "fictional-library", version: "1" },
  release: null,
  upstream: null,
  missingImports: [],
  header: null,
};

it.each([
  ["no module at all", []],
  ["only inherited modules", [INHERITED]],
] as const)("offers a new Run where a project has no data model yet: %s", async (_case, modules) => {
  vi.mocked(listOntologyTerms).mockResolvedValue({
    version: `fictional@${"a".repeat(40)}`,
    modules,
    terms: [],
    namespaces: [],
    upstreamRepositories: [],
  });
  await act(async () => {
    root.render(
      createElement(OntologyVersionView, {
        projectId: PROJECT,
        commit: "a".repeat(40),
        isLatest: true,
        failingTerms: null,
        slice: null,
        onSelectionChange: () => undefined,
        selection: { version: null, termIri: null, ...readOntologyView(new URLSearchParams()) },
      }),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });

  expect(container.textContent).toContain("ontologyViewer.empty.title");
  expect(container.querySelector(`button[data-project="${PROJECT}"]`)).not.toBeNull();
  // What the project consults does not depend on a data model of its own (C-B12).
  expect(container.querySelector(`[data-vocabularies="${"a".repeat(40)}"]`)).not.toBeNull();
});
